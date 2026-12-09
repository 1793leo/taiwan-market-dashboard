import requests, re, os
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36", "Accept-Language": "zh-TW"}
def P(*a): print(*a, flush=True)
best = None
for yr in ("115", "114"):
    r = requests.get("https://doc.twse.com.tw/server-java/t57sb01", params={"step": 1, "colorchg": 1, "co_id": "A00025", "year": yr, "mtype": "E", "seamon": ""}, headers=UA, timeout=60)
    r.encoding = "big5"
    t = re.sub(r"\s+", " ", r.text)
    for row in re.findall(r"<tr.*?</tr>", t):
        if "ESG" in row and ("台灣" in row or "臺灣" in row) and "永續優質" in row:
            fn = re.findall(r"[0-9_A-Z]+_E\d+_\d\.pdf", row)
            P("ROW", yr, re.sub(r"<[^>]+>", "|", row)[:400], fn)
            if fn: best = fn[0]
    if best: break
if best:
    u = f"https://doc.twse.com.tw/server-java/t57sb01?step=9&kind=E&co_id=A00025&filename={best}"
    r = requests.get(u, headers=UA, timeout=120)
    if r.content[:4] != b"%PDF":
        l = re.search(r"href=['\"]([^'\"]+\.pdf)['\"]", r.text, re.I); u2 = "https://doc.twse.com.tw" + l.group(1) if not l.group(1).startswith("http") else l.group(1)
        r = requests.get(u2, headers=UA, timeout=180)
    os.makedirs("out", exist_ok=True); open(f"out/00888_{best}", "wb").write(r.content); P("OK", best, len(r.content), r.content[:4])
