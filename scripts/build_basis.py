# -*- coding: utf-8 -*-
"""股指期货基差 / 期限结构 → data/basis.js

行情：新浪单合约日线 InnerFuturesNewService.getDailyKLine?symbol=IF2412
现货：沪深300（东财 1.000300）
近月 = 到期日最近的合约（剩余 ≥3 天）；远月 = 近月之后的第一个季月合约。
年化基差率 = (期货 − 现货) / 现货 × 365 / 剩余天数 × 100
"""
import io, json, os, sys, time, urllib.request, datetime, gzip

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "basis.js")
CACHE = os.path.join(ROOT, "data", "basiscache")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"
DAYS = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 90


def _get(url, referer="https://finance.sina.com.cn/"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def spot_close(n=260):
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=1.000300"
           "&fields1=f1,f2,f3&fields2=f51,f53&klt=101&fqt=1&end=20500101&lmt=%d" % n)
    try:
        d = json.loads(_get(url, "https://quote.eastmoney.com/").decode("utf-8", "ignore"))
        out = {}
        for k in (d.get("data") or {}).get("klines") or []:
            p = k.split(",")
            out[p[0]] = float(p[1])
        if out:
            return out
    except Exception:  # noqa: BLE001
        pass
    # 东财被限流时回落腾讯（沪深300 日线）
    tx = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000300,day,,,%d,qfq" % n)
    d2 = json.loads(_get(tx, "https://gu.qq.com/").decode("utf-8", "ignore"))
    node = ((d2.get("data") or {}).get("sh000300") or {})
    rows = node.get("qfqday") or node.get("day") or []
    out = {}
    for row in rows:
        out[row[0]] = float(row[2])
    return out


def contract_daily(sym, ref=None):
    os.makedirs(CACHE, exist_ok=True)
    c = os.path.join(CACHE, sym + ".json.gz")
    if os.path.exists(c):
        try:
            with gzip.open(c, "rb") as f:
                hit = json.loads(f.read().decode("utf-8"))
        except Exception:
            hit = {}
        # 缓存里已经有参照交易日之后的行情就不必再抓；否则视为过期重抓
        if hit and (not ref or max(hit.keys()) >= ref):
            return hit
    url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%%20_%s=/"
           "InnerFuturesNewService.getDailyKLine?symbol=%s" % (sym, sym))
    try:
        raw = _get(url).decode("gbk", "ignore")
    except Exception:
        return {}
    i, j = raw.find("(["), raw.rfind("])")
    rows = []
    if i >= 0 and j > i:
        try:
            rows = json.loads(raw[i + 1:j + 1]) or []
        except Exception:
            rows = []
    out = {}
    for r in rows:
        try:
            out[r["d"]] = {"c": float(r["c"]), "v": float(r.get("v") or 0), "oi": float(r.get("p") or 0)}
        except Exception:
            continue
    with gzip.open(c, "wb") as f:
        f.write(json.dumps(out).encode("utf-8"))
    time.sleep(0.2)
    return out


def third_friday(y, m):
    d = datetime.date(y, m, 1)
    off = (4 - d.weekday()) % 7
    return d + datetime.timedelta(days=off + 14)


def months_between(start, end):
    y, m = start
    while (y, m) <= end:
        yield y, m
        m += 1
        if m > 12:
            m = 1
            y += 1


def main():
    spot = spot_close(260)
    dates = sorted(spot.keys())[-DAYS:]
    y0, m0 = map(int, dates[0].split("-")[:2])
    y1, m1 = map(int, dates[-1].split("-")[:2])
    syms = ["IF%02d%02d" % (y % 100, m) for y, m in months_between((y0, m0), (y1 + 1, m1))]
    ref = dates[-1]
    data = {s: contract_daily(s, ref) for s in syms}
    good = sorted([s for s in syms if data.get(s)])
    print("contracts:", len(good), good)

    def candidates(day, min_days=7):
        dt = datetime.date(int(day[:4]), int(day[5:7]), int(day[8:10]))
        out = []
        for s in good:
            yy = 2000 + int(s[2:4]); mm = int(s[4:6])
            exp = third_friday(yy, mm)
            left = (exp - dt).days
            if left < min_days:
                continue
            price = (data[s].get(day) or {}).get("c")
            if not price:
                continue
            out.append({"s": s, "mm": mm, "exp": exp, "left": left, "f": price})
        out.sort(key=lambda x: x["exp"])
        return out

    rows = []
    for d in dates:
        s0 = spot[d]
        cand = candidates(d)
        if not cand:
            continue
        near = cand[0]
        far = None
        for c in cand:
            if c["mm"] in (3, 6, 9, 12) and c["exp"] > near["exp"]:
                far = c
                break
        rec = {"d": d, "spot": s0}
        for tag, item in (("near", near), ("far", far)):
            if not item:
                continue
            b = item["f"] - s0
            rec[tag] = {"s": item["s"], "b": round(b, 2),
                        "r": round(b / s0 * 365.0 / item["left"] * 100, 2),
                        "left": item["left"]}
        rows.append(rec)

    meta = {
        "asOf": rows[-1]["d"],
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "days": len(rows),
        "source": "新浪期货单合约日线 + 东财沪深300",
        "note": "基差=期货−现货；年化基差率=基差/现货×365/剩余天数。负值=贴水（对冲成本），正值=升水。近月=最近到期合约，远月=其后第一个季月。",
    }
    out = {
        "meta": meta,
        "dates": [r["d"] for r in rows],
        "spot": [r["spot"] for r in rows],
        "near_c": [(r.get("near") or {}).get("s") for r in rows],
        "near_b": [(r.get("near") or {}).get("b") for r in rows],
        "near_r": [(r.get("near") or {}).get("r") for r in rows],
        "far_c": [(r.get("far") or {}).get("s") for r in rows],
        "far_b": [(r.get("far") or {}).get("b") for r in rows],
        "far_r": [(r.get("far") or {}).get("r") for r in rows],
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：股指期货基差与期限结构 */\n")
        f.write("window.BASIS_DATA = ")
        f.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")
    print("days=%d asOf=%s bytes=%d" % (len(rows), meta["asOf"], os.path.getsize(OUT)))
    print("last:", json.dumps(rows[-1], ensure_ascii=False))
    print("mid :", json.dumps(rows[len(rows) // 2], ensure_ascii=False))
    print("first:", json.dumps(rows[0], ensure_ascii=False))


if __name__ == "__main__":
    main()
