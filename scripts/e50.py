"""
0050強度（日級別）：每日 0050 漲跌幅 − 0056 漲跌幅。
  兩檔皆取證交所 STOCK_DAY 個股日成交資訊（收盤價、漲跌價差）。
  漲跌幅 = 漲跌價差 ÷ (收盤價 − 漲跌價差)，參考價已含除息／分割調整，除息日不會被算成下跌；
  除息日證交所不提供漲跌價差，改以 TWT49U 除權息參考價計算。
資料存 data/e50.csv（0050）、data/e56.csv（0056），網站輸出 data/e50_daily.json。
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path

import pandas as pd

import twdata

CODES = {"0050": "e50.csv", "0056": "e56.csv"}
START = dt.date(2025, 12, 1)   # 回補過去一年


def ex_ref(day: dt.date, code: str):
    """證交所 TWT49U 除權息計算結果：回傳該檔當天的除權息參考價"""
    d = day.strftime("%Y%m%d")
    j = twdata._request("GET", "https://www.twse.com.tw/rwd/zh/exRight/TWT49U",
                        params={"startDate": d, "endDate": d, "response": "json"})
    f = [twdata._clean_field(x) for x in j.get("fields") or []]
    if not j.get("data"):
        return None
    ic = f.index("股票代號")
    ir = next(i for i, x in enumerate(f) if "參考價" in x)
    for r in j["data"]:
        if str(r[ic]).strip() == code:
            time.sleep(3)
            return twdata.num(r[ir])
    return None


def fetch_month(y: int, m: int, code: str) -> list[dict]:
    j = twdata._request("GET", "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY",
                        params={"date": f"{y}{m:02d}01", "stockNo": code, "response": "json"})
    f = [twdata._clean_field(x) for x in j.get("fields") or []]
    if not j.get("data"):
        return []
    ic, ich = f.index("收盤價"), f.index("漲跌價差")
    out = []
    for d in j["data"]:
        close = twdata.num(d[ic])
        s = re.sub(r"<[^>]+>", "", str(d[ich])).strip()
        mag = twdata.num(re.sub(r"^[+\-X]", "", s))
        if close is None or mag is None:
            continue
        chg = -mag if s.startswith("-") else mag
        day = twdata.roc_to_date(d[0])
        if s.startswith("X"):          # 除權息日：漲跌價差不提供，改以除權息參考價計算
            ref = ex_ref(day, code)
            chg = round(close - ref, 4) if ref else None
            if chg is None:
                continue
        out.append({"date": twdata.roc_to_date(d[0]).isoformat(), "close": close, "change": chg})
    return out


def update(data: Path, log=print):
    for code, fn in CODES.items():
        _update(data / fn, code, log)


def _update(p: Path, code: str, log=print):
    df = pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["date", "close", "change"])
    have = set(df["date"])
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    months, y, m = [], START.year, START.month
    while (y, m) <= (today.year, today.month):
        months.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    # 除權息日舊資料（漲跌價差為 0）需重抓
    bad = {d[:7] for d in df[df["change"] == 0]["date"]} if len(df) else set()
    have_m = {d[:7] for d in have} - bad
    # 已有的月份只重抓最近兩個月
    todo = [ym for ym in months if f"{ym[0]}-{ym[1]:02d}" not in have_m or ym >= months[-2]]
    rows = []
    for y, m in todo:
        try:
            rows += fetch_month(y, m, code)
        except Exception as e:  # noqa: BLE001
            log(f"{code} {y}-{m:02d} 失敗 {e}")
        time.sleep(3)
    if rows:
        new = pd.DataFrame(rows)
        df = pd.concat([df[~df["date"].isin(new["date"])], new]).sort_values("date")
        df.to_csv(p, index=False)
    log(f"{code} 日資料 {len(df)} 天（本次抓 {len(todo)} 個月）")


def write(data: Path, site: Path):
    fs = [data / fn for fn in CODES.values()]
    if not all(p.exists() for p in fs):
        return
    def load(p):
        e = pd.read_csv(p)
        e = e[e["date"] >= START.isoformat()].copy()
        e["r"] = e["change"] / (e["close"] - e["change"]) * 100
        return e[["date", "close", "r"]]
    m = load(fs[0]).merge(load(fs[1]), on="date", suffixes=("50", "56")).dropna().sort_values("date")
    rows = [[r.date, round(r.close50, 2), round(r.r50, 3), round(r.close56, 2), round(r.r56, 3), round(r.r50 - r.r56, 3)]
            for r in m.itertuples()]
    out = site / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "e50_daily.json").write_text(json.dumps({"fields": ["date", "e50", "r50", "e56", "r56", "diff"], "rows": rows},
                                                   separators=(",", ":")), encoding="utf-8")
    print(f"e50_daily: {len(rows)} 天")
