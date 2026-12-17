import requests, re, json
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
r=requests.get("https://tw.stock.yahoo.com/calendar/earnings-call",headers=H,timeout=60)
t=r.text
print("STORES", sorted(set(re.findall(r'"(\w+Store)":\{', t))))
for kw in ("\\u6cd5\\u8aaa","CalendarStore","\"earningsCall\""):
    for m in list(re.finditer(re.escape(kw), t))[:3]:
        print("KW", kw, m.start(), t[m.start()-200:m.start()+1500].replace("\n"," "))
