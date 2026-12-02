"""抓 Yahoo Finance 台股 1 分 K（最近約 30 天），按交易日存成 data/<代號>/<日期>.json，並更新 data/index.json。
用法: python3 scripts/fetch.py            # 抓 stocks.json 裡全部
已存在的交易日不重抓（當天收盤前的半天資料除外）。
"""
import json, os, time, urllib.request, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TW = dt.timezone(dt.timedelta(hours=8))
STOCKS = json.load(open(os.path.join(ROOT, "stocks.json"), encoding="utf-8"))
UA = {"User-Agent": "Mozilla/5.0"}

def get(sym, p1, p2):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&period1={p1}&period2={p2}"
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                d = json.load(r)["chart"]
            if d.get("result"): return d["result"][0]
            return None
        except Exception as e:
            print("  retry", sym, e); time.sleep(3)
    return None

def yahoo_sym(code, market):
    return f"{code}.{'TWO' if market == 'otc' else 'TW'}"

def fetch(code, market):
    sym = yahoo_sym(code, market)
    now = int(time.time()); days = {}
    for back in (28, 21, 14, 7):
        p1 = now - back * 86400; p2 = min(now, p1 + 7 * 86400)
        r = get(sym, p1, p2)
        if not r or "timestamp" not in r: continue
        q = r["indicators"]["quote"][0]
        for i, t in enumerate(r["timestamp"]):
            o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
            if None in (o, h, l, c): continue
            d = dt.datetime.fromtimestamp(t, TW)
            if not (dt.time(9, 0) <= d.time() <= dt.time(13, 30)): continue
            days.setdefault(d.strftime("%Y-%m-%d"), {})[t] = [t, round(o, 2), round(h, 2), round(l, 2), round(c, 2), int((v or 0) / 1000)]
        time.sleep(1)
    return days

def main():
    idx_path = os.path.join(DATA, "index.json")
    idx = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {"stocks": {}}
    today = dt.datetime.now(TW).strftime("%Y-%m-%d")
    closed = dt.datetime.now(TW).time() >= dt.time(14, 0)
    for s in STOCKS:
        code, name, market = s["code"], s["name"], s.get("market", "twse")
        print(code, name)
        days = fetch(code, market)
        os.makedirs(os.path.join(DATA, code), exist_ok=True)
        ent = idx["stocks"].get(code, {"name": name, "market": market, "days": {}})
        ent["name"], ent["market"] = name, market
        for day in sorted(days):
            if day == today and not closed: continue          # 盤中不存半天
            bars = [days[day][t] for t in sorted(days[day])]
            if len(bars) < 200: continue                       # 資料不完整
            json.dump(bars, open(os.path.join(DATA, code, day + ".json"), "w"), separators=(",", ":"))
            ent["days"][day] = {"o": bars[0][1], "c": bars[-1][4], "h": max(b[2] for b in bars), "l": min(b[3] for b in bars), "n": len(bars)}
        # 平盤價＝前一交易日收盤
        ds = sorted(ent["days"])
        for a, b in zip(ds, ds[1:]): ent["days"][b]["pc"] = ent["days"][a]["c"]
        idx["stocks"][code] = ent
        print("  days", len(ent["days"]))
    idx["updated"] = dt.datetime.now(TW).strftime("%Y-%m-%d %H:%M")
    json.dump(idx, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
