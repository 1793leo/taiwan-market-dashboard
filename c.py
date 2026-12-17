import requests, re, json
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
r=requests.get("https://tw.stock.yahoo.com/calendar/earnings-call",headers=H,timeout=60)
t=r.text; print("len",len(t), r.status_code)
for k in ("earningsCall","EarningsCall","_td-stock/api","resource/","calendar"):
    print(k, sorted(set(re.findall(r'[\w./;:-]{0,60}'+re.escape(k)+r'[\w./;:=,-]{0,120}', t)))[:12])
i=t.find("法說"); print(t[i-1500:i+1500] if i>0 else "no 法說")
m=re.search(r'root\.App\.main\s*=\s*(\{.*?\});\s*\n', t, re.S)
if m:
    j=json.loads(m.group(1)); s=json.dumps(j, ensure_ascii=False)
    k=s.find("法說"); print("STATE", len(s)); 
    for mm in re.finditer(r'"(\w*[Ee]arning\w*)"', s): pass
    print(sorted(set(re.findall(r'"(\w*[Cc]all\w*)"', s)))[:40])
    i=s.find('"earningsCall'); print(s[i:i+3000])
