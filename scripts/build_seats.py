# -*- coding: utf-8 -*-
"""中金所前 20 会员持仓（席位净多单）→ data/seats.js

数据源：http://www.cffex.com.cn/sj/ccpm/{yyyymm}/{dd}/{P}_1.csv
每个文件含该品种全部合约（当月/下月/季月…）的成交持仓排名，GBK 编码。
净多单 = Σ前20 持买单量 − Σ前 20 持卖单量（按品种把合约加总）。
"""
import io
import json
import os
import sys
import time
import urllib.request
import gzip

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "seats.js")
CACHE = os.path.join(ROOT, "data", "seatcache")
BASE = "http://www.cffex.com.cn/sj/ccpm/%s/%s/%s_1.csv"
PRODUCTS = ["IF", "IH", "IC", "IM"]
DAYS = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 60
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": "http://www.cffex.com.cn/",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch(product, day):
    cache = os.path.join(CACHE, "%s-%s.csv.gz" % (product, day))
    if os.path.exists(cache):
        with gzip.open(cache, "rb") as f:
            return f.read()
    url = BASE % (day[:6], day[6:], product)
    try:
        raw = _get(url)
    except Exception:
        return None
    try:
        txt = raw.decode("gbk")
    except Exception:
        txt = raw.decode("utf-8", "ignore")
    if "会员简称" not in txt:
        return None
    os.makedirs(CACHE, exist_ok=True)
    with gzip.open(cache, "wb") as f:
        f.write(raw)
    return raw


def parse(raw):
    try:
        txt = raw.decode("gbk")
    except Exception:
        txt = raw.decode("utf-8", "ignore")
    total_long = total_short = 0
    contracts = 0
    for line in txt.splitlines()[2:]:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 12:
            continue
        try:
            total_long += int(parts[7])
            total_short += int(parts[10])
            contracts += 1
        except Exception:
            continue
    if not contracts:
        return None
    return {"long": total_long, "short": total_short, "n": contracts}


def hs300_daily(n=200):
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=1.000300"
           "&fields1=f1,f2,f3&fields2=f51,f53&klt=101&fqt=1&end=20500101&lmt=%d" % n)
    data = json.loads(_get(url).decode("utf-8", "ignore"))
    ks = (data.get("data") or {}).get("klines") or []
    out = {}
    for k in ks:
        p = k.split(",")
        out[p[0].replace("-", "")] = float(p[1])
    return out


def main():
    from concurrent.futures import ThreadPoolExecutor
    hs = hs300_daily(200)
    dates = sorted(hs.keys())[-DAYS:]
    tasks = [(p, d) for d in dates for p in PRODUCTS]

    def work(t):
        p, d = t
        return p, d, parse(fetch(p, d))

    results = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for p, d, agg in ex.map(work, tasks):
            results.setdefault(d, {})[p] = agg
    rows = []
    for d in dates:
        rec = {"d": d}
        for p in PRODUCTS:
            agg = results.get(d, {}).get(p)
            if agg:
                rec[p] = agg["long"] - agg["short"]
                rec[p + "_l"] = agg["long"]
                rec[p + "_s"] = agg["short"]
            else:
                rec[p] = None
        if any(rec.get(p) is not None for p in PRODUCTS):
            rows.append(rec)
    meta = {
        "asOf": rows[-1]["d"] if rows else None,
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "days": len(rows),
        "unit": "手",
        "source": "中金所 会员成交持仓排名（前20名）",
        "note": "净多单 = Σ前20持买单量 − Σ前20持卖单量，按品种把全部合约加总；空单含套保，净空增不必然看空。",
    }
    out = {"meta": meta, "dates": [r["d"] for r in rows],
           "hs300": [hs.get(r["d"]) for r in rows]}
    for p in PRODUCTS:
        out[p] = [r.get(p) for r in rows]
        out[p + "L"] = [r.get(p + "_l") for r in rows]
        out[p + "S"] = [r.get(p + "_s") for r in rows]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：中金所前20会员席位净多单 */\n")
        f.write("window.SEATS_DATA = ")
        f.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")
    print("days=%d asOf=%s" % (len(rows), meta["asOf"]))
    if rows:
        last = rows[-1]
        print("latest:", {k: last.get(k) for k in ["d"] + PRODUCTS})
    print("written %s (%d bytes)" % (OUT, os.path.getsize(OUT)))


if __name__ == "__main__":
    main()
