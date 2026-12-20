import requests, re
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
r=requests.get("https://opendata.tdcc.com.tw/getOD.ashx?id=1-5",headers=H,timeout=120)
print("OD", r.status_code, len(r.content)); t=r.content.decode("utf-8-sig","replace"); print(t[:400]); print([l for l in t.splitlines() if l.split(",")[1:2]==["2330"]][:17])
s=requests.Session(); s.headers.update(H)
g=s.get("https://www.tdcc.com.tw/portal/zh/smWeb/qryStock",timeout=60)
print("QRY", g.status_code, len(g.text))
tok=re.search(r'name="SYNCHRONIZER_TOKEN" value="([^"]+)"', g.text); uri=re.search(r'name="SYNCHRONIZER_URI" value="([^"]+)"', g.text); meth=re.search(r'name="method" value="([^"]+)"', g.text)
print(tok and tok.group(1)[:10], uri and uri.group(1), meth and meth.group(1))
dates=re.findall(r'<option value="(\d{8})"', g.text); print("dates", dates[:5])
fields=re.findall(r'name="([^"]+)"', g.text); print(sorted(set(fields))[:40])
if tok and dates:
    d={"SYNCHRONIZER_TOKEN":tok.group(1),"SYNCHRONIZER_URI":uri.group(1) if uri else "/portal/zh/smWeb/qryStock","method":meth.group(1) if meth else "submit","firDate":dates[0],"scaDate":dates[1],"sqlMethod":"StockNo","stockNo":"2330","stockName":""}
    p=s.post("https://www.tdcc.com.tw/portal/zh/smWeb/qryStock",data=d,timeout=60)
    i=p.text.find("400,001"); print("POST", p.status_code, p.text[i-300:i+1500] if i>0 else p.text[:1500])
