"""
ETF 調整日相關：整理各追蹤 ETF（標的指數）定期審核的資料截止日、審核基準日、生效日。

規則來源：各投信公開說明書所載標的指數之編製規則（臺灣指數公司、富時羅素、MSCI、ICE）。
依規則以交易日曆推算最近一次與下一次的實際日期：
  - 已過去的日期使用 data/taiex.csv 的實際交易日；
  - 未來日期以平日扣除已知／預估休市日推算（標示「預估」，遇颱風等臨時休市會順延）。
輸出：_site/data/etf/adjust.json
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import etf

# 已知／預估休市日（未來部分；過去日期以實際交易日為準）
HOLIDAYS = {
    "2026-12-25",
    "2027-01-01", "2027-02-03", "2027-02-04", "2027-02-05", "2027-02-08", "2027-02-09", "2027-02-10",
    "2027-03-01", "2027-04-05", "2027-04-06", "2027-04-30", "2027-06-09", "2027-09-15", "2027-09-28",
    "2027-10-11", "2027-10-25", "2027-12-24",
}

TIP = "臺灣指數公司"
# 各 ETF 的定期審核規則
#   kind: index / futures / active / unknown
#   rule: 推算日期用的規則代號（見 events()）；months：審核月份
RULES = {
    "0050": dict(index="臺灣50指數", src="富時羅素／證交所", rule="ftse", months=[3, 6, 9, 12],
                 cutoff="生效日前 4 週的星期一收盤資料", base="審核月第一個星期五公告", eff="審核月第三個星期五收盤後（次一交易日起）"),
    "006208": dict(same="0050"),
    "0052": dict(index="臺灣資訊科技指數", src="富時羅素／證交所", rule="ftse", months=[3, 6, 9, 12],
                 cutoff="生效日前 4 週的星期一收盤資料", base="審核月第一個星期五公告", eff="審核月第三個星期五收盤後（次一交易日起）"),
    "0056": dict(index="臺灣高股息指數", src="富時羅素／證交所", rule="ftse", months=[6, 12], trans=5,
                 cutoff="生效日前 4 週的星期一收盤資料", base="審核月第一個星期五公告", eff="審核月第三個星期五收盤後（次一交易日起）"),
    "00850": dict(index="臺灣永續指數", src="富時羅素／證交所", rule="ftse_pm", months=[6, 12],
                  cutoff="審核月前一個月最後一個交易日", base="審核月公告", eff="審核月第三個星期五收盤後（次一交易日起）"),
    "00692": dict(index="臺灣公司治理100指數", src="證交所", rule="cg100", months=[7],
                  cutoff="7 月第 3 個交易日收盤資料", base="7 月第 7 個交易日公告", eff="7 月第 13 個交易日"),
    "00878": dict(index="MSCI臺灣ESG永續高股息精選30指數", src="MSCI", rule="msci", months=[5, 11],
                  cutoff="4／10 月最後 10 個營業日之一（MSCI 公布）", base="5／11 月中旬公布", eff="5／11 月最後一個交易日收盤後"),
    "00922": dict(index="MSCI台灣領袖50精選指數", src="MSCI", rule="msci", months=[5, 11],
                  cutoff="4／10 月最後 10 個營業日之一（MSCI 公布）", base="5／11 月中旬公布", eff="5／11 月最後一個交易日收盤後"),
    "00713": dict(index="特選高股息低波動指數", src=TIP, rule="pm7", months=[6, 12], trans=8,
                  cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00881": dict(index="特選臺灣上市上櫃FactSet科技龍頭通訊指數", src=TIP, rule="pm7", months=[4, 10],
                  cutoff="3／9 月最後一個交易日", base="4／10 月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00919": dict(index="特選臺灣上市上櫃精選高息指數", src=TIP, rule="may17_dec7", months=[5, 12], trans=8,
                  cutoff="5 月第 10 個交易日／11 月最後一個交易日", base="5 月第 17 個／12 月第 7 個交易日",
                  eff="基準日後間隔 5 個交易日", extra="權重審核：2／8 月最後交易日為資料截止日，其後第 7 個交易日為基準日（僅超過權重上限時調整）"),
    "00927": dict(index="特選臺灣上市上櫃半導體收益指數", src=TIP, rule="may17_dec7", months=[5, 12],
                  cutoff="5 月第 10 個交易日／11 月最後一個交易日", base="5 月第 17 個／12 月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "009816": dict(index="特選臺灣TOP50指數", src=TIP, rule="pm7", months=[2, 5, 8, 11],
                   cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00918": dict(index="特選臺灣上市上櫃優選股利高填息30指數", src=TIP, rule="m10_17", months=[6, 12],
                  cutoff="審核月第 10 個交易日", base="審核月第 17 個交易日", eff="基準日後間隔 5 個交易日"),
    "00929": dict(index="特選臺灣上市上櫃科技優息指數", src=TIP, rule="m7_plus7", months=[6, 12], trans=8,
                  cutoff="審核月第 7 個交易日", base="資料截止日後第 7 個交易日", eff="基準日後間隔 5 個交易日",
                  extra="權重審核：2／8 月最後交易日為資料截止日，其後第 7 個交易日為基準日（僅超過權重上限時調整）"),
    "00940": dict(index="特選臺灣價值高息指數", src=TIP, rule="pm7", months=[5, 11], trans=5,
                  cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00900": dict(index="特選臺灣上市上櫃高股息30指數", src=TIP, rule="pm7", months=[4, 7, 12], trans=5,
                  cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00923": dict(index="特選臺灣ESG低碳50指數", src=TIP, rule="m7_plus10", months=[3, 6, 9, 12],
                  cutoff="審核月第 7 個交易日", base="資料截止日後第 10 個交易日", eff="基準日後間隔 5 個交易日"),
    "00939": dict(index="特選臺灣上市上櫃高息動能指數", src=TIP, rule="m10_17", months=[5],
                  cutoff="5 月第 10 個交易日", base="5 月第 17 個交易日", eff="基準日後間隔 5 個交易日",
                  extra="權重審核：1 月（資料截至 12 月最後交易日、1 月第 7 個交易日基準）、9 月（第 10／第 17 個交易日）"),
    "00915": dict(index="特選臺灣上市上櫃多因子優選高股息30指數", src=TIP, rule="m10_17", months=[6, 12], trans=5,
                  cutoff="審核月第 10 個交易日", base="審核月第 17 個交易日", eff="基準日後間隔 5 個交易日"),
    "00934": dict(index="特選臺灣上市上櫃優選成長高股息指數", src=TIP, rule="pm7", months=[4, 9], trans=3,
                  cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00935": dict(index="特選臺灣上市上櫃FactSet創新科技50指數", src=TIP, rule="pm7", months=[4, 10],
                  cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00947": dict(index="特選臺灣上市上櫃IC設計動能指數", src=TIP, rule="pm7", months=[2, 5, 8, 11], trans=3,
                  cutoff="前一個月最後一個交易日", base="審核月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00896": dict(index="特選臺灣上市上櫃綠能及電動車指數", src=TIP, rule="pm7", months=[5, 11],
                  cutoff="4／10 月最後一個交易日", base="5／11 月第 7 個交易日", eff="基準日後間隔 5 個交易日"),
    "00891": dict(index="NYSE FactSet臺灣ESG永續關鍵半導體指數", src="ICE", rule="ice4fri", months=[1, 4, 7, 10],
                  cutoff="公開說明書未載明", base="—", eff="審核月第四個星期五收盤後（次一交易日起）"),
    "00892": dict(index="NYSE FactSet台灣核心半導體指數", src="ICE", rule="ice4fri", months=[4, 10],
                  cutoff="公開說明書未載明", base="—", eff="審核月第四個星期五收盤後（次一交易日起）"),
    "00941": dict(index="NYSE FactSet上游半導體指數", src="ICE", rule=None, months=[],
                  cutoff="未查得", base="未查得", eff="未查得（全球股票，ICE 規則）"),
    "00888": dict(index="富時台灣ESG優質指數", src="富時羅素", rule="ftse3fri", months=[3, 9],
                  cutoff="公開說明書未載明", base="—", eff="審核月第三個星期五收盤後（次一交易日起）"),
}
FUTURES = {"00631L": "臺灣50指數單日正向2倍", "00632R": "臺灣50指數單日反向1倍", "00685L": "臺指日報酬兩倍指數",
           "00675L": "臺指日報酬兩倍指數", "00663L": "臺指日報酬兩倍指數"}


class Cal:
    def __init__(self):
        self.past = etf.trading_days()
        self.last = self.past[-1]
        self.days = list(self.past)
        d = dt.date.fromisoformat(self.last)
        end = dt.date.today() + dt.timedelta(days=500)
        while d < end:
            d += dt.timedelta(days=1)
            s = d.isoformat()
            if d.weekday() < 5 and s not in HOLIDAYS:
                self.days.append(s)
        self.idx = {d: i for i, d in enumerate(self.days)}

    def month(self, y, m):
        p = f"{y:04d}-{m:02d}"
        return [d for d in self.days if d.startswith(p)]

    def nth(self, y, m, n):
        return self.month(y, m)[n - 1]

    def last_of(self, y, m):
        return self.month(y, m)[-1]

    def add(self, d, n):
        return self.days[self.idx[d] + n]

    def next_td(self, d):
        """d 之後（不含）的第一個交易日"""
        return next(x for x in self.days if x > d)

    def on_or_before(self, d):
        return [x for x in self.days if x <= d][-1]


def nth_weekday(y, m, wd, n):
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(wd - d.weekday()) % 7)
    return (d + dt.timedelta(weeks=n - 1)).isoformat()


def prev_month(y, m):
    return (y - 1, 12) if m == 1 else (y, m - 1)


def event(cal: Cal, rule: str, y: int, m: int) -> dict | None:
    py, pm = prev_month(y, m)
    try:
        if rule == "pm7" or rule == "ftse_pm_tip":
            c, b = cal.last_of(py, pm), cal.nth(y, m, 7)
            return dict(cutoff=c, base=b, eff=cal.add(b, 6))
        if rule == "m10_17":
            c, b = cal.nth(y, m, 10), cal.nth(y, m, 17)
            return dict(cutoff=c, base=b, eff=cal.add(b, 6))
        if rule == "may17_dec7":
            return event(cal, "m10_17" if m == 5 else "pm7", y, m)
        if rule == "m7_plus7":
            c = cal.nth(y, m, 7); b = cal.add(c, 7)
            return dict(cutoff=c, base=b, eff=cal.add(b, 6))
        if rule == "m7_plus10":
            c = cal.nth(y, m, 7); b = cal.add(c, 10)
            return dict(cutoff=c, base=b, eff=cal.add(b, 6))
        if rule in ("ftse", "ftse_pm", "ftse3fri"):
            fri3 = nth_weekday(y, m, 4, 3)
            eff = cal.next_td(cal.on_or_before(fri3))
            if rule == "ftse":
                c = (dt.date.fromisoformat(nth_weekday(y, m, 4, 3)) + dt.timedelta(days=3) - dt.timedelta(weeks=4)).isoformat()
                return dict(cutoff=cal.on_or_before(c), base=cal.on_or_before(nth_weekday(y, m, 4, 1)), eff=eff)
            if rule == "ftse_pm":
                return dict(cutoff=cal.last_of(py, pm), base=None, eff=eff)
            return dict(cutoff=None, base=None, eff=eff)
        if rule == "ice4fri":
            fri4 = nth_weekday(y, m, 4, 4)
            return dict(cutoff=None, base=None, eff=cal.next_td(cal.on_or_before(fri4)))
        if rule == "cg100":
            return dict(cutoff=cal.nth(y, m, 3), base=cal.nth(y, m, 7), eff=cal.nth(y, m, 13))
        if rule == "msci":
            return dict(cutoff=None, base=None, eff=cal.next_td(cal.last_of(y, m)))
    except (IndexError, KeyError, StopIteration):
        return None
    return None


def build(site: Path, today: str | None = None):
    cal = Cal()
    today = today or dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()
    t = dt.date.fromisoformat(today)
    rows, upcoming = [], []
    for code in etf.ETFS:
        name = etf.NAMES.get(code, code)
        if code in FUTURES:
            rows.append(dict(code=code, name=name, kind="futures", index=FUTURES[code], src="期貨",
                             note="期貨型 ETF，持有期貨契約、每月轉倉，無成分股定期審核"))
            continue
        if code.endswith("A"):
            rows.append(dict(code=code, name=name, kind="active", index="—", src="主動式",
                             note="主動式 ETF，無追蹤指數，由經理人自行調整持股"))
            continue
        r = RULES.get(code)
        if r is None:
            rows.append(dict(code=code, name=name, kind="unknown", note="尚未整理"))
            continue
        if "same" in r:
            r = RULES[r["same"]]
        evs = []
        if r.get("rule"):
            for k in range(-14, 16):
                mm = (t.month - 1 + k) % 12 + 1
                yy = t.year + (t.month - 1 + k) // 12
                if mm in r["months"]:
                    e = event(cal, r["rule"], yy, mm)
                    if e:
                        e["ym"] = f"{yy}-{mm:02d}"
                        e["est"] = any(v and v > cal.last for v in (e.get("cutoff"), e.get("base"), e.get("eff")))
                        evs.append(e)
        last = [e for e in evs if e["eff"] <= today]
        nxt = [e for e in evs if e["eff"] > today]
        row = dict(code=code, name=name, kind="index", index=r["index"], src=r["src"], months=r["months"],
                   cutoff=r["cutoff"], base=r["base"], eff=r["eff"], trans=r.get("trans"), extra=r.get("extra"),
                   last=last[-1] if last else None, next=nxt[0] if nxt else None)
        rows.append(row)
        for e in nxt[:2]:
            for key, lab in (("cutoff", "資料截止日"), ("base", "審核基準日"), ("eff", "生效日")):
                if e.get(key) and e[key] >= today:
                    upcoming.append(dict(date=e[key], code=code, name=name, what=lab, ym=e["ym"], est=e["est"] and e[key] > cal.last))
    upcoming.sort(key=lambda x: (x["date"], x["code"]))
    out = site / "data" / "etf"
    out.mkdir(parents=True, exist_ok=True)
    (out / "adjust.json").write_text(json.dumps({"today": today, "cal_last": cal.last, "rows": rows,
                                                 "upcoming": [u for u in upcoming if u["date"] <= (t + dt.timedelta(days=120)).isoformat()]},
                                                ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"etf 調整日：{len(rows)} 檔，近期事件 {len(upcoming)} 筆")


if __name__ == "__main__":
    import sys
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/site"))
