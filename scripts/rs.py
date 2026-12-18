"""
RS強勢：IBD／Minervini 式相對強度評等（RS Rating, 1～99）。
  （半年版）分數 = 0.4×R32 + 0.2×R63 + 0.2×R95 + 0.2×R126  —— 把 IBD 一年四季的結構縮成半年、每 1.5 個月一段
        Rn = 今日還原價 ÷ n 個交易日前還原價（還原價以每日「收盤 ÷ (收盤 − 漲跌)」連乘，已排除除權息與分割；
             較早月份資料沒有漲跌欄時改用收盤 ÷ 前日收盤）
  RS = 分數在全體上市櫃普通股（近 126 日資料完整者）中的百分位數，換算成 1～99。
  頁面列出：近 20 日平均成交量 > 1,000 張且 RS > 90 的個股。
網站輸出 data/rs.json。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

LOOK = (32, 63, 95, 126)
W = (0.4, 0.2, 0.2, 0.2)
MIN_AVG20_LOTS = 1000
MIN_RS = 90


def _load(data: Path) -> pd.DataFrame:
    fr = []
    for mk in ("twse", "tpex"):
        fs = sorted((data / "stocks" / mk).glob("20*.csv"))[-8:]        # 約 8 個月
        for f in fs:
            d = pd.read_csv(f, dtype={"code": str})
            if "change" not in d:
                d["change"] = np.nan          # 較早的檔案沒有漲跌欄，改用前一日收盤計算
            d["mkt"] = "上市" if mk == "twse" else "上櫃"
            fr.append(d[["date", "code", "name", "close", "change", "volume", "mkt"]])
    return pd.concat(fr).drop_duplicates(["date", "mkt", "code"])


def write(data: Path, site: Path):
    df = _load(data)
    days = sorted(df["date"].unique())
    last = days[-1]
    df["key"] = df["mkt"] + df["code"]
    ref = df["close"] - df["change"]
    df["r"] = np.where((ref > 0) & df["close"].notna() & df["change"].notna(), df["close"] / ref, np.nan)
    ret = df.pivot(index="date", columns="key", values="r").reindex(days)
    # 沒有漲跌欄的日子：以收盤 ÷ 前一個有成交日的收盤補上（未排除除權息）
    px = df.pivot(index="date", columns="key", values="close").reindex(days)
    raw = px / px.ffill().shift(1)
    ret = ret.where(ret.notna() | px.isna(), raw)
    vol = df.pivot(index="date", columns="key", values="volume").reindex(days)
    # 還原價指數：缺值（停牌）當天視為不變
    idx = ret.fillna(1.0).cumprod()
    have = ret.notna().cumsum()
    n = len(days)
    if n < LOOK[-1] + 1:
        print(f"rs: 交易日 {n} 天不足"); return
    cur = idx.iloc[-1]
    score = sum(w * cur / idx.iloc[-1 - k] for w, k in zip(W, LOOK))
    # 需在今天有交易，且近 126 日至少有 120 天資料
    ok = ret.iloc[-1].notna() & ((have.iloc[-1] - have.iloc[-1 - LOOK[-1]]) >= 120)
    score = score[ok]
    rs = (score.rank(pct=True) * 99).clip(1, 99).round().astype(int)
    avg20 = vol.iloc[-20:].mean() / 1000
    info = df[df["date"] == last].set_index("key")
    rows = []
    for k, v in rs.items():
        if v <= MIN_RS or avg20.get(k, 0) <= MIN_AVG20_LOTS:
            continue
        x = info.loc[k]
        rr = {m: round((cur[k] / idx.iloc[-1 - m][k] - 1) * 100, 1) for m in (21, 63, 126)}
        rows.append({"code": x["code"], "name": x["name"], "mkt": x["mkt"], "close": float(x["close"]),
                     "chg": round((ret.iloc[-1][k] - 1) * 100, 2), "avg20": int(round(avg20[k])),
                     "r1": rr[21], "r3": rr[63], "r6": rr[126], "rs": int(v), "score": round(float(score[k]), 4)})
    rows.sort(key=lambda r: (-r["rs"], -r["score"]))
    out = {"date": last, "universe": int(len(rs)), "min_rs": MIN_RS, "min_avg20": MIN_AVG20_LOTS, "rows": rows}
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "rs.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                                           encoding="utf-8")
    print(f"rs: {last} 母體 {len(rs)} 檔，符合 {len(rows)} 檔")
