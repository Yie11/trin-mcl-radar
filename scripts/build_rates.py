# -*- coding: utf-8 -*-
"""资金价格（利率）→ data/rates.js

数据源：
- 交易所国债逆回购 GC001 / GC007 日线：东财 push2his（secid=1.204001 / 1.204007），真实成交价，代表资金价格。
- Shibor 最新快照：中国货币网静态 JSON（仅当日各期限，历史接口不可得）。
"""
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "rates.js")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36"
DAYS = 90


def _get(url, ref="https://data.eastmoney.com/"):
    """走 core 的统一入口：连接复用 + 限流 + 重试。"""
    return core._get(url, referer=ref).decode("utf-8", "ignore")


def kline(secid, n=140):
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=%s"
           "&fields1=f1,f2,f3&fields2=f51,f53&klt=101&fqt=1&end=20500101&lmt=%d" % (secid, n))
    d = json.loads(_get(url))
    ks = ((d.get("data") or {}).get("klines")) or []
    out = {}
    for k in ks:
        p = k.split(",")
        try:
            out[p[0]] = float(p[1])
        except Exception:
            pass
    return out


def kline_tx(code, n=140):
    """腾讯日线兜底（东财被封时用）：code 形如 sh204001。"""
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq"
           % (code, n))
    raw = core._get(url, referer="https://gu.qq.com/").decode("utf-8", "ignore")
    obj = json.loads(raw)
    node = ((obj.get("data") or {}).get(code) or {})
    kl = node.get("qfqday") or node.get("day") or []
    out = {}
    for row in kl:
        if len(row) >= 3:
            try:
                out[str(row[0])] = float(row[2])
            except Exception:  # noqa: BLE001
                continue
    return out


def kline_any(secid, tx_code, n=140):
    try:
        out = kline(secid, n)
        if out:
            print("  %s: 东财 %d 天" % (tx_code, len(out)))
            return out
    except Exception as e:  # noqa: BLE001
        print("  %s: 东财失败(%s)，回落腾讯" % (tx_code, type(e).__name__))
    out = kline_tx(tx_code, n)
    print("  %s: 腾讯 %d 天" % (tx_code, len(out)))
    return out


def shibor_snapshot():
    """返回 {'date': '2026-11-27', 'on': 1.28, 'w1':..., 'm1':..., 'm3':..., 'y1':...}"""
    try:
        raw = _get("https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/shibor/shibor.json",
                   "https://www.chinamoney.com.cn/")
        d = json.loads(raw)
        data = d.get("data") or {}
        show = (data.get("showDateCN") or "").split(" ")[0]
        rows = d.get("records") or data.get("shiborList") or []
        out = {"date": show}
        mapping = {"O/N": "on", "ON": "on", "1W": "w1", "1M": "m1", "3M": "m3", "1Y": "y1"}
        for r in rows:
            k = mapping.get(str(r.get("termCode") or r.get("tenor") or "").strip())
            if not k:
                continue
            try:
                out[k] = float(r.get("shibor") or r.get("rate") or 0)
            except Exception:
                pass
        return out
    except Exception as e:
        print("shibor snapshot fail:", e)
        return None


def main():
    g1 = kline_any("1.204001", "sh204001")
    g7 = kline_any("1.204007", "sh204007")
    dates = sorted(set(list(g1.keys()) + list(g7.keys())))[-DAYS:]
    rows = []
    for d in dates:
        rows.append({"d": d, "gc1": g1.get(d), "gc7": g7.get(d)})
    sh = shibor_snapshot()
    meta = {
        "asOf": rows[-1]["d"] if rows else None,
        "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "days": len(rows),
        "unit": "%",
        "source": "上交所国债逆回购 GC001/GC007（东财行情）；Shibor 快照来自中国货币网",
        "note": "交易所回购利率是真实成交的资金价格，月末/季末/缴税期会季节性飙升；Shibor 仅取到当日快照，历史接口不可得。",
    }
    out = {"meta": meta,
           "dates": [r["d"] for r in rows],
           "gc1": [r["gc1"] for r in rows],
           "gc7": [r["gc7"] for r in rows],
           "shibor": sh}
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：资金价格（GC001/GC007 + Shibor 快照） */\n")
        f.write("window.RATES_DATA = ")
        f.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")
    print("days=%d asOf=%s" % (len(rows), meta["asOf"]))
    print("latest:", rows[-1] if rows else None)
    print("shibor:", sh)
    print("written %s (%d bytes)" % (OUT, os.path.getsize(OUT)))


if __name__ == "__main__":
    main()
