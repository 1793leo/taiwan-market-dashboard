import requests, json, os
H={"User-Agent":"Mozilla/5.0"}
os.makedirs("out",exist_ok=True)
j=requests.get("https://www.twse.com.tw/rwd/zh/afterTrading/BWIBBU_d",params={"date":"20261130","selectType":"ALL","response":"json"},headers=H,timeout=60).json()
json.dump(j,open("out/bwibbu.json","w"),ensure_ascii=False)
print(j.get("stat"), len(j.get("data",[])), j.get("fields"))
