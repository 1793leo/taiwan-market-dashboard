"""
盤中均線：盤中每 1 分鐘（09:30 起）統計「股價在盤中均價之上／之下」的普通股家數，上市、上櫃分開。

  個股盤中均價：Yahoo 股市 StockServices.stockList 直接提供的 avgPrice（不自行計算）
  個股現價：同一支 API 的 price
  大盤：證交所 MIS 加權指數 t00、櫃買指數 o00
  成交值：該市場普通股 turnoverM（百萬元）加總，用來畫每分鐘成交值柱狀圖

執行期間每分鐘把當日資料推到 live 分支（intraday.json，網頁盤中直接讀取）；
收盤後把整天的資料存成 data/intraday/YYYY-MM-DD.json，供網頁回看。
用法：python scripts/intraday.py [--once]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import twdata  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TPE = dt.timezone(dt.timedelta(hours=8))
YAHOO = "https://tw.stock.yahoo.com/_td-stock/api/resource/StockServices.stockList;fields=avgPrice;symbols="
BATCH = 50           # Yahoo 一次最多 50 檔
START, END = "09:30", "13:30"
UA = {"User-Agent": twdata.HEADERS["User-Agent"]}


def now() -> dt.datetime:
    return dt.datetime.now(TPE)


def codes(market: str) -> list[str]:
    p = DATA / ("shares_twse.csv" if market == "tw" else "shares_tpex.csv")
    return [r["code"] for r in csv.DictReader(open(p, encoding="utf-8")) if twdata.COMMON_STOCK_RE.match(r["code"])]


def num(x):
    if isinstance(x, dict):
        x = x.get("raw")
    try:
        v = float(str(x).replace(",", ""))
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def fetch_batch(symbols: list[str]) -> list[dict]:
    for attempt in range(3):
        try:
            r = requests.get(YAHOO + quote(",".join(symbols), safe=""), headers=UA, timeout=20)
            r.raise_for_status()
            return r.json()
        except Exception:  # noqa: BLE001
            time.sleep(1 + attempt)
    return []


def sweep(universe: dict[str, list[str]]) -> dict:
    jobs = []
    for mk, cs in universe.items():
        sfx = ".TW" if mk == "tw" else ".TWO"
        for i in range(0, len(cs), BATCH):
            jobs.append((mk, [c + sfx for c in cs[i:i + BATCH]]))
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda j: (j[0], fetch_batch(j[1])), jobs))
    out = {mk: {"up": 0, "dn": 0, "eq": 0, "n": 0, "turn": 0.0, "status": set(), "time": ""} for mk in universe}
    for mk, rows in results:
        o = out[mk]
        for x in rows:
            o["status"].add(x.get("marketStatus"))
            o["time"] = max(o["time"], x.get("regularMarketTime") or "")
            p, a, v = num(x.get("price")), num(x.get("avgPrice")), num(x.get("volume"))
            o["turn"] += num(x.get("turnoverM")) or 0
            if not p or not a or not v:
                continue          # 尚未成交或無均價
            o["n"] += 1
            if p > a:
                o["up"] += 1
            elif p < a:
                o["dn"] += 1
            else:
                o["eq"] += 1
    return out


def index_quotes() -> dict:
    r = requests.get("https://mis.twse.com.tw/stock/api/getStockInfo.jsp",
                     params={"ex_ch": "tse_t00.tw|otc_o00.tw", "json": "1", "delay": "0"}, headers=UA, timeout=15)
    out = {}
    for x in r.json().get("msgArray", []):
        mk = "tw" if x.get("c") == "t00" else "ot"
        out[mk] = {"z": num(x.get("z")), "y": num(x.get("y")), "h": num(x.get("h")), "l": num(x.get("l")), "d": x.get("d")}
    return out


def push_live(doc: dict, workdir: Path):
    """把最新資料推到 live 分支（只保留一個 commit，避免分支膨脹）。
    raw.githubusercontent.com 會快取同一網址 5 分鐘（忽略查詢參數），所以每分鐘另存 m/HHMM.json，
    網頁依時間組出最新一分鐘的檔名讀取；只保留最近 6 分鐘的檔案。"""
    body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    (workdir / "intraday.json").write_text(body, encoding="utf-8")
    m = workdir / "m"
    m.mkdir(exist_ok=True)
    if doc["points"]:
        (m / f"{doc['points'][-1]['t'].replace(':', '')}.json").write_text(body, encoding="utf-8")
    for old in sorted(m.glob("*.json"))[:-6]:
        old.unlink()
    g = ["git", "-C", str(workdir)]
    subprocess.run(g + ["add", "-A", "."], check=True)
    subprocess.run(g + ["-c", "user.name=github-actions[bot]",
                        "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                        "commit", "-q", "--amend", "-m", f"live {doc['date']} {doc['points'][-1]['t'] if doc['points'] else ''}"],
                   check=True)
    subprocess.run(g + ["push", "-q", "-f", "origin", "HEAD:live"], check=False)


def save_day(doc: dict):
    p = DATA / "intraday" / f"{doc['date']}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"saved {p}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="只抓一次（測試用）")
    ap.add_argument("--livedir", default="", help="live 分支的工作目錄")
    ap.add_argument("--seed", default="", help="中途重新啟動時，接續 live 分支上已有的當日資料")
    a = ap.parse_args()

    universe = {"tw": codes("tw"), "ot": codes("ot")}
    today = now().date().isoformat()
    p = DATA / "intraday" / f"{today}.json"
    doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"date": today, "points": []}
    if a.seed and Path(a.seed).exists():
        try:
            sd = json.loads(Path(a.seed).read_text(encoding="utf-8"))
            if sd.get("date") == today and len(sd.get("points", [])) > len(doc["points"]):
                doc = sd
                print(f"接續 live 資料 {len(doc['points'])} 筆")
        except ValueError:
            pass
    doc.setdefault("prev", {})
    livedir = Path(a.livedir) if a.livedir else None

    # 等到 09:30
    while not a.once and now().strftime("%H:%M") < START:
        time.sleep(15)

    while True:
        t0 = now()
        hm = t0.strftime("%H:%M")
        if hm > "13:33" and not a.once:
            break
        try:
            idx = index_quotes()
        except Exception as e:  # noqa: BLE001
            print("index 失敗", e)
            idx = {}
        if idx and idx.get("tw", {}).get("d") and idx["tw"]["d"] != today.replace("-", ""):
            print("今天不是交易日，結束")
            return
        s = sweep(universe)
        stamp = min(hm, END)
        pt = {"t": stamp}
        for mk in universe:
            o = s[mk]
            pt[mk] = [o["up"], o["dn"], o["eq"], o["n"], round(o["turn"], 1),
                      (idx.get(mk) or {}).get("z")]
            if (idx.get(mk) or {}).get("y"):
                doc["prev"][mk] = idx[mk]["y"]
        # 同一分鐘（含收盤後 13:30 的最後一筆）只保留最新
        doc["points"] = [x for x in doc["points"] if x["t"] != stamp] + [pt]
        doc["updated"] = t0.strftime("%H:%M:%S")
        print(f"{hm} 上市 均價上 {pt['tw'][0]} 下 {pt['tw'][1]} / 上櫃 均價上 {pt['ot'][0]} 下 {pt['ot'][1]}"
              f"  ({(now() - t0).total_seconds():.1f}s)", flush=True)
        if livedir:
            push_live(doc, livedir)
        save_day(doc) if (a.once or hm >= END) else None
        if a.once:
            break
        # 對齊到下一分鐘的第 5 秒
        nxt = (t0 + dt.timedelta(minutes=1)).replace(second=5, microsecond=0)
        time.sleep(max(1, (nxt - now()).total_seconds()))
    save_day(doc)


if __name__ == "__main__":
    main()
