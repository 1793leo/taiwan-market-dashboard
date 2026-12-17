import requests, re, json
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
r=requests.get("https://tw.stock.yahoo.com/calendar/earnings-call",headers=H,timeout=60)
t=r.text
for m in re.finditer("twCalendarEarningsCall", t):
    print("AT", m.start(), t[m.start()-300:m.start()+2500].replace("\n"," "))
    break
i=t.find("法說會"); print("FA", i, t[i-800:i+800])
for kw in ("2330","companyName","symbol"):
    j=t.find(kw); print(kw, j, t[j-200:j+300] if j>0 else "")
