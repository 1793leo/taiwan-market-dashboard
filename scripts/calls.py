"""
法說會行事曆：爬 Yahoo 股市「法說會」行事曆（https://tw.stock.yahoo.com/calendar/earnings-call）。
頁面內嵌 root.App.main 的 CalendarsStore.data.calendars：{ "YYYY-MM-DDT00:00:00+08:00": { "earningsCall": [...] } }。
依 eventId 累積到 data/calls.json；網站輸出 data/calls.json（今天往前 60 天起的事件）。
每天台北 06:07 由「盤後更新 & 部署」排程執行。
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import requests

URL = "https://tw.stock.yahoo.com/calendar/earnings-call"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
TPE = dt.timezone(dt.timedelta(hours=8))
AHEAD = 30
MIN_AVG60_LOTS = 1000
# 不顯示的產業（比對證交所 ISIN 產業別名稱的關鍵字）
EXCLUDE_IND = ("紡織", "金融", "造紙", "鋼鐵", "食品", "橡膠", "觀光", "運動休閒", "居家生活", "文化創意", "文創")


def _store(html: str) -> dict:
    """從頁面取出 CalendarsStore 的 JSON（以括號配對截取）"""
    i = html.find('"CalendarsStore":')
    if i < 0:
        return {}
    i = html.index("{", i)
    depth, j, in_str, esc = 0, i, False, False
    while j < len(html):
        c = html[j]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return json.loads(html[i:j + 1])
        j += 1
    return {}


def _get(params=None) -> dict:
    for k in range(3):
        try:
            r = requests.get(URL, params=params, headers=UA, timeout=60)
            r.raise_for_status()
            return ((_store(r.text).get("data") or {}).get("calendars")) or {}
        except Exception:  # noqa: BLE001
            time.sleep(5 * (k + 1))
    return {}


def _rows(cals: dict) -> list[dict]:
    out = []
    for _, v in cals.items():
        for e in (v or {}).get("earningsCall") or []:
            t = dt.datetime.fromisoformat(e["date"]).astimezone(TPE)
            out.append({
                "id": e.get("eventId") or f'{e.get("symbol")}-{t:%Y%m%d%H%M}',
                "date": t.strftime("%Y-%m-%d"), "time": t.strftime("%H:%M"),
                "code": (e.get("symbol") or "").split(".")[0], "name": e.get("symbolName") or "",
                "mkt": "上櫃" if (e.get("symbol") or "").endswith(".TWO") else "上市",
                "place": e.get("place") or "", "info": e.get("information") or "",
            })
    return out


def update_industry(data: Path, log=print):
    """證交所 ISIN 有價證券代號表的產業別（上市 strMode=2、上櫃 strMode=4），每 7 天更新一次"""
    import io
    import pandas as pd
    p = data / "industry.csv"
    if p.exists() and time.time() - p.stat().st_mtime < 7 * 86400 and len(p.read_text(encoding="utf-8")) > 1000:
        return
    rows = []
    for mode in (2, 4):
        r = requests.get("https://isin.twse.com.tw/isin/C_public.jsp", params={"strMode": mode}, headers=UA, timeout=90)
        r.encoding = "big5"
        t = pd.read_html(io.StringIO(r.text), header=0)[0]
        c0, ci = t.columns[0], next(c for c in t.columns if "產業別" in str(c))
        for _, x in t.iterrows():
            v = str(x[c0]).replace("\u3000", " ").split()
            ind = x[ci]
            if len(v) >= 2 and v[0].isdigit() and len(v[0]) == 4 and isinstance(ind, str) and ind.strip():
                rows.append({"code": v[0], "industry": ind.strip()})
        time.sleep(2)
    if len(rows) > 1000:
        pd.DataFrame(rows).drop_duplicates("code").to_csv(p, index=False)
        log(f"產業別：{len(rows)} 檔")


def update(data: Path, log=print):
    try:
        update_industry(data, log)
    except Exception as e:  # noqa: BLE001
        log(f"產業別更新失敗 {e}")
    p = data / "calls.json"
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    byid = {e["id"]: e for e in old}
    today = dt.datetime.now(TPE).date()
    cals = _get()
    got = {k[:10] for k in cals}
    rows = _rows(cals)
    # 頁面若只給當天，逐日帶 date 參數往後抓；參數無效（拿不到新日期）就停止
    for n in range(1, AHEAD + 1):
        d = (today + dt.timedelta(days=n)).isoformat()
        if d in got:
            continue
        c = _get({"date": d})
        new = {k[:10] for k in c} - got
        if not new:
            log(f"法說會：date 參數無新資料（{d}），停止逐日抓取")
            break
        got |= new
        rows += _rows(c)
        time.sleep(1)
    for e in rows:
        byid[e["id"]] = e
    keep = (today - dt.timedelta(days=120)).isoformat()
    allr = sorted((e for e in byid.values() if e["date"] >= keep), key=lambda e: (e["date"], e["time"], e["code"]))
    p.write_text(json.dumps(allr, ensure_ascii=False, indent=0), encoding="utf-8")
    log(f"法說會：本次 {len(rows)} 筆，涵蓋 {sorted(got)[:1]}~{sorted(got)[-1:]}，累計 {len(allr)} 筆")


def _avg60(data: Path) -> dict[str, float]:
    """近 60 個交易日平均成交量（張）"""
    import pandas as pd
    out = {}
    for mk in ("twse", "tpex"):
        fs = sorted((data / "stocks" / mk).glob("20*.csv"))[-4:]
        if not fs:
            continue
        df = pd.concat([pd.read_csv(f, dtype={"code": str}, usecols=["date", "code", "volume"]) for f in fs])
        days = sorted(df["date"].unique())[-60:]
        g = df[df["date"].isin(days)].groupby("code")["volume"].sum() / len(days) / 1000
        out.update(g.to_dict())
    return out


def write(data: Path, site: Path):
    """輸出時排除：近 60 日均量 < 1,000 張，或屬於排除產業的個股"""
    import pandas as pd
    p = data / "calls.json"
    if not p.exists():
        return
    rows = json.loads(p.read_text(encoding="utf-8"))
    ip = data / "industry.csv"
    ind = dict(pd.read_csv(ip, dtype={"code": str}).values) if ip.exists() else {}
    avg = _avg60(data)
    keep = []
    for e in rows:
        i = ind.get(e["code"], "")
        if any(k in i for k in EXCLUDE_IND):
            continue
        if avg.get(e["code"], 0) < MIN_AVG60_LOTS:
            continue
        keep.append({**e, "industry": i, "avg60": int(round(avg[e["code"]]))})
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "calls.json").write_text(json.dumps(keep, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"calls: {len(rows)} 筆 → 篩選後 {len(keep)} 筆（產業別 {len(ind)} 檔）")
