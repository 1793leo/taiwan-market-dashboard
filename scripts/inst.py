"""
法人買賣超：外資、投信近一日個股買賣超，依金額排序。

資料來源
  上市：證交所 T86 三大法人買賣超日報
        外資 = 外陸資買賣超股數（不含外資自營商）；投信 = 投信買賣超股數
  上櫃：櫃買中心 三大法人買賣明細 insti/dailyTrade
        欄位位置：4 外資及陸資（不含外資自營商）淨買股數、13 投信淨買股數
金額 = 買賣超股數 × 當日收盤價（收盤價、成交量取自 data/stocks）。
原始資料存 data/inst/YYYY-MM-DD.csv（market, code, name, foreign, trust；單位：股），
網站輸出 data/inst.json（最近一個交易日）。
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import pandas as pd

import twdata

COLS = ["market", "code", "name", "foreign", "trust"]


def fetch_twse(date: dt.date) -> list[dict]:
    j = twdata._request("GET", "https://www.twse.com.tw/rwd/zh/fund/T86",
                        params={"date": date.strftime("%Y%m%d"), "selectType": "ALLBUT0999", "response": "json"})
    if j.get("stat") != "OK" or not j.get("data"):
        raise twdata.NoData(f"T86 {date}")
    f = [twdata._clean_field(x) for x in j["fields"]]
    ic, iname = f.index("證券代號"), f.index("證券名稱")
    ifo = next(i for i, x in enumerate(f) if x.startswith("外陸資買賣超股數") and "不含" in x)
    itr = next(i for i, x in enumerate(f) if x == "投信買賣超股數")
    return [{"market": "twse", "code": str(d[ic]).strip(), "name": str(d[iname]).strip(),
             "foreign": twdata.num(d[ifo]), "trust": twdata.num(d[itr])} for d in j["data"]]


def fetch_tpex(date: dt.date) -> list[dict]:
    j = twdata._request("GET", "https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade",
                        params={"type": "Daily", "sect": "EW", "date": date.strftime("%Y/%m/%d"), "response": "json"})
    tables = j.get("tables") or []
    tbl = next((t for t in tables if t.get("data")), None)
    if not tbl:
        raise twdata.NoData(f"TPEx insti {date}")
    rows = []
    for d in tbl["data"]:
        if len(d) < 14:
            continue
        rows.append({"market": "tpex", "code": str(d[0]).strip(), "name": str(d[1]).strip(),
                     "foreign": twdata.num(d[4]), "trust": twdata.num(d[13])})
    return rows


def _trading_days(data: Path, n: int) -> list[str]:
    fs = sorted((data / "stocks" / "twse").glob("20*.csv"))[-3:]
    days = sorted(set(pd.concat([pd.read_csv(p, usecols=["date"]) for p in fs])["date"])) if fs else []
    return days[-n:]


def update(data: Path, log=print):
    folder = data / "inst"
    folder.mkdir(parents=True, exist_ok=True)
    for d in _trading_days(data, 20):          # 缺的日子補抓（已有的跳過）
        p = folder / f"{d}.csv"
        old = pd.read_csv(p, dtype={"code": str}) if p.exists() else pd.DataFrame(columns=COLS)
        have = set(old["market"])
        day = dt.date.fromisoformat(d)
        new = []
        for mk, fn in (("twse", fetch_twse), ("tpex", fetch_tpex)):
            if mk in have:
                continue
            try:
                rows = fn(day)
                new += rows
                log(f"inst {mk} {d}: {len(rows)} 檔")
            except twdata.NoData:
                log(f"inst {mk} {d}: 尚未公布")
            except Exception as e:  # noqa: BLE001
                log(f"inst {mk} {d}: 失敗 {e}")
            time.sleep(3)
        if new:
            pd.concat([old, pd.DataFrame(new, columns=COLS)]).to_csv(p, index=False)


def _prices(data: Path, d: str) -> pd.DataFrame:
    frames = []
    for mk in ("twse", "tpex"):
        p = data / "stocks" / mk / f"{d[:7]}.csv"
        if p.exists():
            f = pd.read_csv(p, dtype={"code": str}, usecols=["date", "code", "close", "change", "volume"])
            f = f[f["date"] == d].copy()
            f["market"] = mk
            frames.append(f)
    return pd.concat(frames) if frames else pd.DataFrame()


def write(data: Path, site: Path):
    fs = sorted((data / "inst").glob("20*.csv"))
    # 最近一個兩市場都到齊的交易日；都沒有就用最新的一天
    pick = next((p for p in reversed(fs) if set(pd.read_csv(p, usecols=["market"])["market"]) >= {"twse", "tpex"}),
                fs[-1] if fs else None)
    if pick is None:
        return
    d = pick.stem
    df = pd.read_csv(pick, dtype={"code": str}).drop_duplicates(["market", "code"])
    px = _prices(data, d)
    if px.empty:
        return
    # 只保留普通股（data/stocks 已過濾為普通股）
    df = df.merge(px, on=["market", "code"])
    out = {"date": d, "markets": sorted(set(df["market"]))}
    for who in ("foreign", "trust"):
        rows = []
        for r in df.itertuples():
            sh = getattr(r, who)
            if not sh or pd.isna(sh) or not r.close:
                continue
            prev = r.close - r.change if pd.notna(r.change) else None
            rows.append({
                "code": r.code, "name": r.name, "mkt": "上市" if r.market == "twse" else "上櫃",
                "close": r.close, "chg": round(r.change / prev * 100, 2) if prev else None,
                "lots": int(round(sh / 1000)), "amt": round(sh * r.close / 1e8, 3),
                "pv": round(abs(sh) / r.volume * 100, 1) if r.volume else None,
            })
        out[who] = {"buy": sorted([x for x in rows if x["amt"] > 0], key=lambda x: -x["amt"]),
                    "sell": sorted([x for x in rows if x["amt"] < 0], key=lambda x: x["amt"])}
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "inst.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                                             encoding="utf-8")
    write_anom(data, site)
    print(f"inst: {d} 外資買 {len(out['foreign']['buy'])} 賣 {len(out['foreign']['sell'])}，"
          f"投信買 {len(out['trust']['buy'])} 賣 {len(out['trust']['sell'])}")


# ---------------------------------------------------------------- 外資操作異常股
def tick(x: float) -> float:
    return 0.01 if x < 10 else 0.05 if x < 50 else 0.1 if x < 100 else 0.5 if x < 500 else 1 if x < 1000 else 5


def limit_up_price(ref: float) -> float:
    """漲停價：參考價 × 1.1 以下、符合該價位升降單位的最高價"""
    import math
    raw = ref * 1.1
    t = tick(raw)
    return round(math.floor(raw / t + 1e-9) * t, 2)


def limit_down_price(ref: float) -> float:
    """跌停價：參考價 × 0.9 以上、符合該價位升降單位的最低價"""
    import math
    raw = ref * 0.9
    t = tick(raw)
    return round(math.ceil(raw / t - 1e-9) * t, 2)


def write_anom(data: Path, site: Path):
    """當日收盤漲停且外資賣超、或收盤跌停且外資買超的普通股"""
    days = {}
    for p in sorted((data / "inst").glob("20*.csv")):
        d = p.stem
        df = pd.read_csv(p, dtype={"code": str}).drop_duplicates(["market", "code"])
        px = _prices(data, d)
        if px.empty:
            continue
        df = df.merge(px, on=["market", "code"])
        rows = []
        for r in df.itertuples():
            if pd.isna(r.change) or not r.close or pd.isna(r.foreign) or abs(r.foreign) < 1000:   # 未滿 1 張不列
                continue
            ref = r.close - r.change
            if ref <= 0:
                continue
            up = abs(r.close - limit_up_price(ref)) < 1e-6
            dn = abs(r.close - limit_down_price(ref)) < 1e-6
            if not ((up and r.foreign < 0) or (dn and r.foreign > 0)):
                continue
            rows.append({
                "code": r.code, "name": r.name, "mkt": "上市" if r.market == "twse" else "上櫃",
                "type": "漲停・外資賣超" if up else "跌停・外資買超", "up": bool(up),
                "close": r.close, "chg": round(r.change / ref * 100, 2),
                "flots": int(round(r.foreign / 1000)), "famt": round(r.foreign * r.close / 1e8, 3),
                "tlots": None if pd.isna(r.trust) else int(round(r.trust / 1000)),
                "vol": int(r.volume // 1000) if r.volume == r.volume else None,
            })
        days[d] = sorted(rows, key=lambda x: (not x["up"], -abs(x["famt"])))
    (site / "data" / "inst_anom.json").write_text(json.dumps({"days": days}, ensure_ascii=False, separators=(",", ":"),
                                                             allow_nan=False), encoding="utf-8")
    print("inst_anom:", {d: len(v) for d, v in list(days.items())[-3:]})
