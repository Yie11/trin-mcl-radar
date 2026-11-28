#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建「资金分层」数据：沪市 + 深市 四档资金净流入。

数据源：东方财富 资金流日线
  https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get
  secid: 1.000001（上证指数）/ 0.399106（深证综指）
  klines 字段：0=日期 1=主力净流入 2=小单 3=中单 4=大单 5=超大单
              6=主力净占比 7=小单占比 8=中单占比 9=大单占比 10=超大单占比
              11=收盘 12=涨跌幅
输出：data/flow.js -> window.FLOW_DATA
"""
import os
import json
import gzip
import time
import datetime as dt
import urllib.request
import urllib.parse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "flow.js")
CACHE = os.path.join(DATA, "flowcache")

URL = "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
DAYS = 90


def get(url, timeout=20, retries=3):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Referer": "https://quote.eastmoney.com/",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.0 + i)
    raise last


def fetch(secid):
    q = urllib.parse.urlencode({
        "lmt": "0", "klt": "101", "secid": secid,
        "fields1": "f1,f2,f3,f7",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
    })
    url = URL + "?" + q
    txt = get(url)
    obj = json.loads(txt)
    kl = ((obj.get("data") or {}).get("klines")) or []
    rows = []
    for s in kl:
        p = s.split(",")
        if len(p) < 13:
            continue
        rows.append({
            "d": p[0],
            "main": float(p[1] or 0),
            "s": float(p[2] or 0),   # 小单
            "m": float(p[3] or 0),   # 中单
            "l": float(p[4] or 0),   # 大单
            "xl": float(p[5] or 0),  # 超大单
            "close": float(p[11] or 0),
        })
    return rows


def main():
    os.makedirs(CACHE, exist_ok=True)
    sh = fetch("1.000001")
    time.sleep(0.4)
    sz = fetch("0.399106")

    mz = {r["d"]: r for r in sz}
    days = []
    for r in sh:
        if r["d"] in mz:
            days.append(r["d"])
    days = sorted(set(days))[-DAYS:]
    if not days:
        raise SystemExit("no overlapping dates")

    idx_sh = {r["d"]: r for r in sh}
    out = {
        "xl": [], "l": [], "m": [], "s": [], "main": [], "close": [],
        "sh": [], "sz": [],
    }
    for d in days:
        a = idx_sh[d]
        b = mz[d]
        toyi = 1e8
        out["xl"].append(round((a["xl"] + b["xl"]) / toyi, 2))
        out["l"].append(round((a["l"] + b["l"]) / toyi, 2))
        out["m"].append(round((a["m"] + b["m"]) / toyi, 2))
        out["s"].append(round((a["s"] + b["s"]) / toyi, 2))
        out["main"].append(round((a["main"] + b["main"]) / toyi, 2))
        out["close"].append(round(a["close"], 2))
        out["sh"].append(round(a["main"] / toyi, 2))
        out["sz"].append(round(b["main"] / toyi, 2))

    payload = {
        "meta": {
            "asOf": days[-1],
            "generatedAt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "days": len(days),
            "unit": "亿元",
            "source": "东方财富 资金流（沪市 1.000001 + 深市 0.399106 相加）",
            "note": "大资金 = 超大单 + 大单；散户 = 中单 + 小单",
        },
        "dates": days,
        "tiers": out,
    }

    js = "window.FLOW_DATA=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(js)

    n = -1
    big = out["xl"][n] + out["l"][n]
    retail = out["m"][n] + out["s"][n]
    print("saved %s  %d bytes  %d days  %s -> %s" % (OUT, len(js), len(days), days[0], days[-1]))
    print("  最新 %s  超大单 %.2f  大单 %.2f  中单 %.2f  小单 %.2f" % (
        days[-1], out["xl"][n], out["l"][n], out["m"][n], out["s"][n]))
    print("  大资金(超大+大) %.2f 亿  散户(中+小) %.2f 亿" % (big, retail))


if __name__ == "__main__":
    main()
