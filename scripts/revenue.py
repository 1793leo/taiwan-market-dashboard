"""
營收好：最近一個已公布月份營收年增率 > 50%，且最近交易日成交量 > 1,000 張的上市櫃普通股。
  月營收：公開資訊觀測站 t21sc03 月營收彙總表（上市 sii、上櫃 otc；國內、KY 公司），存 data/revenue/YYYY-MM.csv
  成交量、收盤：data/stocks
  網站輸出：data/revenue.json
"""
from __future__ import annotations

import datetime as dt
import io
import json
import time
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0"}
TPE = dt.timezone(dt.timedelta(hours=8))
MIN_YOY = 50.0
MIN_LOTS = 1000


def _months_back(n: int) -> list[tuple[int, int]]:
    t = dt.datetime.now(TPE).date()
    y, m = t.year, t.month
    out = []
    for _ in range(n):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        out.append((y, m))
    return out          # 由近到遠：上個月、上上個月…


def fetch_revenue(y: int, m: int) -> pd.DataFrame:
    rows = []
    for mk in ("sii", "otc"):
        for kind in (0, 1):     # 0 國內公司、1 外國公司（KY）
            url = f"https://mopsov.twse.com.tw/nas/t21/{mk}/t21sc03_{y - 1911}_{m}_{kind}.html"
            r = None
            for i in range(3):
                try:
                    r = requests.get(url, headers=UA, timeout=60)
                    if r.status_code == 200:
                        break
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(5)
            if r is None or r.status_code != 200:
                continue
            r.encoding = "big5"
            try:
                tables = pd.read_html(io.StringIO(r.text))
            except ValueError:
                continue
            for t in tables:
                cols = ["".join(str(x) for x in (c if isinstance(c, tuple) else (c,))).replace(" ", "") for c in t.columns]
                t.columns = cols
                ic = next((c for c in cols if c.endswith("公司代號")), None)
                ir = next((c for c in cols if c.endswith("當月營收")), None)
                il = next((c for c in cols if c.endswith("去年當月營收")), None)
                iy = next((c for c in cols if "去年同月增減" in c), None)
                if not (ic and ir and il):
                    continue
                for _, x in t.iterrows():
                    code = str(x[ic]).strip()
                    if not code.isdigit():
                        continue
                    rev, ly = pd.to_numeric(x[ir], errors="coerce"), pd.to_numeric(x[il], errors="coerce")
                    yoy = pd.to_numeric(x[iy], errors="coerce") if iy else None
                    if pd.isna(yoy) and ly and ly > 0:
                        yoy = (rev / ly - 1) * 100
                    rows.append({"code": code, "rev": rev, "rev_ly": ly, "yoy": None if pd.isna(yoy) else round(float(yoy), 2)})
            time.sleep(2)
    return pd.DataFrame(rows).drop_duplicates("code")


def update(data: Path, log=print):
    d = data / "revenue"
    d.mkdir(parents=True, exist_ok=True)
    for i, (y, m) in enumerate(_months_back(4)):
        p = d / f"{y}-{m:02d}.csv"
        # 最近兩個月份每天重抓（公司陸續公告、有人更正），較早月份抓過就不再抓
        if p.exists() and i >= 2:
            continue
        try:
            df = fetch_revenue(y, m)
        except Exception as e:  # noqa: BLE001
            log(f"月營收 {y}-{m:02d} 失敗 {e}")
            continue
        if len(df) > 100:
            df.to_csv(p, index=False)
            log(f"月營收 {y}-{m:02d}：{len(df)} 家")
        else:
            log(f"月營收 {y}-{m:02d}：尚未公布或資料不足（{len(df)} 家）")


def write(data: Path, site: Path):
    # 最近一個已公布（超過 1,000 家）的月份
    month, rev = None, None
    for p in sorted((data / "revenue").glob("20*.csv"), reverse=True):
        df = pd.read_csv(p, dtype={"code": str})
        if len(df) >= 1000:
            month, rev = p.stem, df
            break
    if rev is None:
        return
    prev = {}
    pm = sorted((data / "revenue").glob("20*.csv"))
    pm = [p for p in pm if p.stem < month]
    if pm:
        d = pd.read_csv(pm[-1], dtype={"code": str})
        prev = {c: (None if pd.isna(v) else float(v)) for c, v in zip(d["code"], d["yoy"])}
    rows, day = [], None
    for mk, lab in (("twse", "上市"), ("tpex", "上櫃")):
        fs = sorted((data / "stocks" / mk).glob("20*.csv"))
        if not fs:
            continue
        st = pd.read_csv(fs[-1], dtype={"code": str})
        last = st["date"].max()
        day = max(day or last, last)
        st = st[st["date"] == last].merge(rev, on="code")
        for x in st.itertuples():
            if pd.isna(x.yoy) or x.yoy <= MIN_YOY or not x.volume or x.volume <= MIN_LOTS * 1000:
                continue
            ref = x.close - x.change if pd.notna(x.change) else None
            rows.append({
                "code": x.code, "name": x.name, "mkt": lab, "close": x.close,
                "chg": round(x.change / ref * 100, 2) if ref else None,
                "lots": int(x.volume // 1000),
                "rev": round(float(x.rev) / 1e5, 2) if pd.notna(x.rev) else None,     # 千元 → 億元
                "yoy": round(float(x.yoy), 2), "pyoy": prev.get(x.code),
            })
    out = {"month": month, "date": day, "min_yoy": MIN_YOY, "min_lots": MIN_LOTS,
           "rows": sorted(rows, key=lambda r: -r["yoy"])}
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "revenue.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                                                encoding="utf-8")
    print(f"revenue: {month} 營收、{day} 成交量，符合 {len(rows)} 檔")
