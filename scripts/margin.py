"""
融資鎖碼股：近 10 個交易日融資增加張數 ÷ 淨成交量（成交量 − 當沖量）＞ 10%，且近 10 日平均成交量 ＞ 1,000 張的上市櫃普通股。

資料來源（每日一檔，存 data/margin/YYYY-MM-DD.csv：market, code, name, mprev, mbal, dt）
  上市融資：證交所 MI_MARGN 融資融券彙總（前日餘額、今日餘額，單位：張）
  上市當沖：證交所 TWTB4U 當日沖銷交易標的及成交量值（當沖成交股數）
  上櫃融資：櫃買中心 margin/balance 上櫃股票融資融券餘額
  上櫃當沖：櫃買中心 intraday/stat 現股當沖交易標的
成交量、收盤取自 data/stocks。
  近 10 日融資增加 = 最後一日融資餘額 − 第一日的前日融資餘額
  近 10 日淨成交量 = Σ(成交股數 − 當沖成交股數) ÷ 1000
網站輸出 data/margin.json。
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import pandas as pd

import twdata

COLS = ["market", "code", "name", "mprev", "mbal", "dt"]
WINDOW = 10
THRESHOLD = 0.10
MIN_AVG_LOTS = 1000          # 近 10 日平均成交量下限（張）


def _tbl(j: dict, key: str) -> dict | None:
    return next((t for t in j.get("tables") or [] if t.get("fields") and any(key in str(f) for f in t["fields"]) and t.get("data")), None)


def fetch_twse(day: dt.date) -> list[dict]:
    d = day.strftime("%Y%m%d")
    j = twdata._request("GET", "https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN",
                        params={"date": d, "selectType": "ALL", "response": "json"})
    t = _tbl(j, "代號")
    if not t:
        raise twdata.NoData(f"MI_MARGN {day}")
    rows = {str(r[0]).strip(): {"market": "twse", "code": str(r[0]).strip(), "name": str(r[1]).strip(),
                                "mprev": twdata.num(r[5]), "mbal": twdata.num(r[6]), "dt": 0.0} for r in t["data"]}
    time.sleep(3)
    j = twdata._request("GET", "https://www.twse.com.tw/rwd/zh/dayTrading/TWTB4U",
                        params={"date": d, "selectType": "All", "response": "json"})
    t = _tbl(j, "證券代號")
    if not t:
        raise twdata.NoData(f"TWTB4U {day}")
    for r in t["data"]:
        c = str(r[0]).strip()
        if c in rows:
            rows[c]["dt"] = twdata.num(r[3]) or 0.0
    return list(rows.values())


def fetch_tpex(day: dt.date) -> list[dict]:
    d = day.strftime("%Y/%m/%d")
    j = twdata._request("GET", "https://www.tpex.org.tw/www/zh-tw/margin/balance", params={"date": d, "response": "json"})
    t = _tbl(j, "資餘額")
    if not t:
        raise twdata.NoData(f"TPEx margin {day}")
    rows = {str(r[0]).strip(): {"market": "tpex", "code": str(r[0]).strip(), "name": str(r[1]).strip(),
                                "mprev": twdata.num(r[2]), "mbal": twdata.num(r[6]), "dt": 0.0} for r in t["data"]}
    time.sleep(3)
    j = twdata._request("GET", "https://www.tpex.org.tw/www/zh-tw/intraday/stat",
                        params={"date": d, "type": "Daily", "response": "json"})
    t = _tbl(j, "證券代號")
    if not t:
        raise twdata.NoData(f"TPEx daytrade {day}")
    for r in t["data"]:
        c = str(r[0]).strip()
        if c in rows:
            rows[c]["dt"] = twdata.num(r[3]) or 0.0
    return list(rows.values())


def _days(data: Path, n: int) -> list[str]:
    fs = sorted((data / "stocks" / "twse").glob("20*.csv"))[-3:]
    return sorted(set(pd.concat([pd.read_csv(p, usecols=["date"]) for p in fs])["date"]))[-n:] if fs else []


def update(data: Path, log=print):
    folder = data / "margin"
    folder.mkdir(parents=True, exist_ok=True)
    for d in _days(data, WINDOW + 5):
        p = folder / f"{d}.csv"
        old = pd.read_csv(p, dtype={"code": str}) if p.exists() else pd.DataFrame(columns=COLS)
        have, new = set(old["market"]), []
        for mk, fn in (("twse", fetch_twse), ("tpex", fetch_tpex)):
            if mk in have:
                continue
            try:
                rows = fn(dt.date.fromisoformat(d))
                new += rows
                log(f"margin {mk} {d}: {len(rows)} 檔")
            except twdata.NoData:
                log(f"margin {mk} {d}: 尚未公布")
            except Exception as e:  # noqa: BLE001
                log(f"margin {mk} {d}: 失敗 {e}")
            time.sleep(3)
        if new:
            pd.concat([old, pd.DataFrame(new, columns=COLS)]).to_csv(p, index=False)


def write(data: Path, site: Path):
    folder = data / "margin"
    complete = [p for p in sorted(folder.glob("20*.csv"))
                if set(pd.read_csv(p, usecols=["market"])["market"]) >= {"twse", "tpex"}]
    if len(complete) < WINDOW:
        print(f"margin: 完整日數 {len(complete)} < {WINDOW}，略過")
        return
    win = [p.stem for p in complete[-WINDOW:]]
    mg = pd.concat([pd.read_csv(p, dtype={"code": str}).assign(date=p.stem) for p in complete[-WINDOW:]])
    mg = mg.drop_duplicates(["date", "market", "code"])
    st = []
    for mk in ("twse", "tpex"):
        for ym in sorted({d[:7] for d in win}):
            p = data / "stocks" / mk / f"{ym}.csv"
            if p.exists():
                f = pd.read_csv(p, dtype={"code": str}, usecols=["date", "code", "name", "close", "change", "volume"])
                st.append(f[f["date"].isin(win)].assign(market=mk))
    st = pd.concat(st).drop_duplicates(["date", "market", "code"])
    m = st.merge(mg[["date", "market", "code", "mprev", "mbal", "dt"]], on=["date", "market", "code"])
    rows = []
    for (mk, code), g in m.groupby(["market", "code"]):
        if len(g) < WINDOW or g["mbal"].isna().any() or pd.isna(g["mprev"].iloc[0]) or g["close"].isna().iloc[-1]:
            continue
        g = g.sort_values("date")
        avg = g["volume"].sum() / WINDOW / 1000
        if avg <= MIN_AVG_LOTS:
            continue
        inc = g["mbal"].iloc[-1] - g["mprev"].iloc[0]
        net = ((g["volume"] - g["dt"].fillna(0)).clip(lower=0).sum()) / 1000
        if inc <= 0 or net <= 0 or inc / net <= THRESHOLD:
            continue
        last, first = g.iloc[-1], g.iloc[0]
        ref0 = first["close"] - first["change"] if pd.notna(first["change"]) and pd.notna(first["close"]) else None
        rows.append({
            "code": code, "name": last["name"], "mkt": "上市" if mk == "twse" else "上櫃",
            "ratio": round(inc / net * 100, 2), "inc": int(inc), "net": int(round(net)), "bal": int(last["mbal"]),
            "dtp": round(g["dt"].fillna(0).sum() / g["volume"].sum() * 100, 1) if g["volume"].sum() > 0 else None,
            "close": float(last["close"]), "avg": int(round(avg)),
            "ret": round((last["close"] / ref0 - 1) * 100, 2) if ref0 else None,
        })
    out = {"from": win[0], "to": win[-1], "window": WINDOW, "threshold": THRESHOLD * 100, "min_avg": MIN_AVG_LOTS,
           "rows": sorted(rows, key=lambda r: -r["ratio"])}
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "margin.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                                               encoding="utf-8")
    print(f"margin: {win[0]}~{win[-1]} 符合 {len(rows)} 檔")
