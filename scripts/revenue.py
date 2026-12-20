"""
營收好大戶持股增加：最近一個已公布月份營收年增率 > 30%、最近交易日成交量 > 1,000 張，
且 400 張以上大戶持股比例較上週增加 > 0.5 個百分點的上市櫃普通股。
  大戶持股：集保結算所股權分散表（持股分級 12～15，即 400,001 股以上）占集保庫存比例
            最新一週取自集保開放資料 1-5（全市場）；上一週若尚未存檔，對候選個股逐檔查集保網站補上
            存 data/tdcc/YYYYMMDD.csv（code, pct400）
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
MIN_YOY = 30.0
MIN_LOTS = 1000
MIN_BIG_DIFF = 0.5        # 400 張以上大戶持股比例週增（百分點）
TD = "https://www.tdcc.com.tw/portal/zh/smWeb/qryStock"
UA2 = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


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


def _candidates(data: Path):
    """營收年增與成交量條件（不含大戶）"""
    month, rev = None, None
    for p in sorted((data / "revenue").glob("20*.csv"), reverse=True):
        df = pd.read_csv(p, dtype={"code": str})
        if len(df) >= 1000:
            month, rev = p.stem, df
            break
    if rev is None:
        return None, None, []
    prev = {}
    pm = [p for p in sorted((data / "revenue").glob("20*.csv")) if p.stem < month]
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
    return month, day, rows


# ---------------------------------------------------------------- 集保大戶持股
def _tdcc_latest(data: Path, log=print) -> str | None:
    """集保開放資料 1-5：最新一週全市場股權分散表 → data/tdcc/YYYYMMDD.csv"""
    r = requests.get("https://opendata.tdcc.com.tw/getOD.ashx?id=1-5", headers=UA2, timeout=180)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.content.decode("utf-8-sig")), dtype=str)
    df.columns = ["date", "code", "lvl", "n", "shares", "pct"]
    df["code"] = df["code"].str.strip()
    df["lvl"] = pd.to_numeric(df["lvl"], errors="coerce")
    df["pct"] = pd.to_numeric(df["pct"], errors="coerce")
    d = str(df["date"].iloc[0]).strip()
    big = df[df["lvl"].between(12, 15)].groupby("code")["pct"].sum().round(2)
    folder = data / "tdcc"
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{d}.csv"
    if not p.exists() or len(pd.read_csv(p)) < len(big):
        big.rename("pct400").to_csv(p, index_label="code")
        log(f"集保股權分散 {d}：{len(big)} 檔")
    return d


def _tdcc_one(s: requests.Session, code: str, date: str) -> float | None:
    """集保網站逐檔查詢某週 400 張以上持股比例"""
    import re
    g = s.get(TD, timeout=60)
    tok = re.search(r'name="SYNCHRONIZER_TOKEN" value="([^"]+)"', g.text)
    if not tok:
        return None
    p = s.post(TD, data={"SYNCHRONIZER_TOKEN": tok.group(1), "SYNCHRONIZER_URI": "/portal/zh/smWeb/qryStock",
                         "method": "submit", "firDate": date, "scaDate": date, "sqlMethod": "StockNo",
                         "stockNo": code, "stockName": ""}, timeout=60)
    tot = 0.0
    for lvl, pct in re.findall(r'<td align="center">(1[2-5])</td>\s*<td align="center">[^<]*</td>\s*<td align="right">[^<]*</td>\s*'
                               r'<td align="right">[^<]*</td>\s*<td align="right">([\d.]+)</td>', p.text):
        tot += float(pct)
    return round(tot, 2) if "400,001" in p.text else None


def update_tdcc(data: Path, log=print):
    latest = _tdcc_latest(data, log)
    folder = data / "tdcc"
    olds = sorted(x.stem for x in folder.glob("20*.csv") if x.stem < latest)
    want = (dt.date(int(latest[:4]), int(latest[4:6]), int(latest[6:])) - dt.timedelta(days=7)).strftime("%Y%m%d")
    prev = olds[-1] if olds and olds[-1] >= want else want
    p = folder / f"{prev}.csv"
    have = pd.read_csv(p, dtype={"code": str}) if p.exists() else pd.DataFrame(columns=["code", "pct400"])
    if p.exists() and len(have) > 1500:
        return                                    # 上一週已是全市場資料
    _, _, rows = _candidates(data)
    need = [r["code"] for r in rows if r["code"] not in set(have["code"])]
    if not need:
        return
    s = requests.Session()
    s.headers.update(UA2)
    got = []
    for c in need:
        try:
            v = _tdcc_one(s, c, prev)
            if v is not None:
                got.append({"code": c, "pct400": v})
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.5)
    if got:
        pd.concat([have, pd.DataFrame(got)]).drop_duplicates("code", keep="last").to_csv(p, index=False)
    log(f"集保 {prev}（上週）逐檔補 {len(got)}/{len(need)} 檔")


def write(data: Path, site: Path):
    month, day, rows = _candidates(data)
    if month is None:
        return
    folder = data / "tdcc"
    snaps = sorted(folder.glob("20*.csv")) if folder.exists() else []
    cur_d = prev_d = None
    cur = prv = {}
    if len(snaps) >= 2:
        cur_d, prev_d = snaps[-1].stem, snaps[-2].stem
        cur = dict(pd.read_csv(snaps[-1], dtype={"code": str}).values)
        prv = dict(pd.read_csv(snaps[-2], dtype={"code": str}).values)
    out_rows = []
    for r in rows:
        a, b = cur.get(r["code"]), prv.get(r["code"])
        if a is None or b is None or a - b <= MIN_BIG_DIFF:
            continue
        out_rows.append({**r, "big": round(float(a), 2), "bigd": round(float(a) - float(b), 2)})
    out = {"month": month, "date": day, "min_yoy": MIN_YOY, "min_lots": MIN_LOTS, "min_big": MIN_BIG_DIFF,
           "tdcc": cur_d, "tdcc_prev": prev_d, "rows": sorted(out_rows, key=lambda r: -r["yoy"])}
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "revenue.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                                                encoding="utf-8")
    print(f"revenue: {month} 營收、{day} 成交量、集保 {prev_d}→{cur_d}，營收量條件 {len(rows)} 檔 → 大戶增加 {len(out_rows)} 檔")
