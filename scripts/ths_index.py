# -*- coding: utf-8 -*-
"""同花顺行业板块指数日线 + 上证指数 → data/ths_idx.js

用来画「板块 vs 上证（归一化）」和「累计超额」，东财被封时的替代方案。
板块代码来自 data/ths_boards.json（90 个行业，概念板块太多不抓）。
"""
import json
import os
import re
import sys
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "ths_idx.js")
BOARDS = os.path.join(ROOT, "data", "ths_boards.json")
CON_MAP = os.path.join(ROOT, "data", "ths_con_idx.json")
SEC_JS = os.path.join(ROOT, "data", "ths_sectors.js")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
KEEP = 120
LOCK = threading.Lock()


def get(url, referer="https://q.10jqka.com.cn/", timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("gbk", "replace")


def ths_kline(code):
    """同花顺板块日线：返回 {date: close}"""
    url = "https://d.10jqka.com.cn/v6/line/bk_%s/01/last.js" % code
    text = get(url)
    body = text[text.index("(") + 1:text.rindex(")")]
    data = json.loads(body).get("data") or ""
    out = {}
    for seg in data.split(";"):
        parts = seg.split(",")
        if len(parts) < 5:
            continue
        try:
            out[parts[0]] = float(parts[4])
        except ValueError:
            continue
    return out


def tx_kline(symbol="sh000001"):
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq"
           % (symbol, KEEP))
    body = get(url, "https://gu.qq.com/")
    obj = json.loads(body)
    node = (obj.get("data") or {}).get(symbol) or {}
    rows = node.get("qfqday") or node.get("day") or []
    out = {}
    for r in rows:
        try:
            out[r[0].replace("-", "")] = float(r[2])
        except (IndexError, ValueError):
            continue
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    boards = json.load(open(BOARDS, encoding="utf-8"))
    ind = [{"c": it["c"], "n": it["n"], "k": "行业"} for it in (boards.get("ind") or [])]
    # 概念板块：cid(30xxxx) → 885xxx 指数代码
    try:
        cmap = json.load(open(CON_MAP, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cmap = {}
    try:
        ss = open(SEC_JS, encoding="utf-8").read()
        sec = json.loads(ss[ss.index("=") + 1:].rstrip().rstrip(";"))
    except Exception:  # noqa: BLE001
        sec = {"list": []}
    for it in sec.get("list") or []:
        if it.get("k") != "概念" or not it.get("c"):
            continue
        code = (cmap.get(it["c"]) or {}).get("code")
        if code:
            ind.append({"c": code, "n": it["n"], "k": "概念"})
    print("板块 %d 个（行业 %d + 概念 %d）" % (
        len(ind), len(boards.get("ind") or []), len(ind) - len(boards.get("ind") or [])))

    series = {}
    lock = threading.Lock()

    def work(item):
        code, name = item["c"], item["n"]
        kind = item.get("k") or "行业"
        for attempt in range(3):
            try:
                s = ths_kline(code)
                if s:
                    with lock:
                        series[code] = (name, s, kind)
                    return
            except Exception:  # noqa: BLE001
                time.sleep(0.8 * (attempt + 1))
        print("  失败:", name)

    threads = []
    for i, item in enumerate(ind):
        t = threading.Thread(target=work, args=(item,))
        t.start()
        threads.append(t)
        time.sleep(0.12)
        if i % 8 == 7:
            for t in threads:
                t.join()
            threads = []
    for t in threads:
        t.join()

    sh = tx_kline()
    if not sh:
        print("上证指数抓取失败，退出")
        return 1

    dates = sorted(sh)[-KEEP:]
    dates = [d for d in dates if all(d in s for _, s, _k in series.values())] if series else dates
    print("公共交易日 %d 天（%s ~ %s）" % (len(dates), dates[0], dates[-1]))

    out_list = []
    for code, (name, s, kind) in series.items():
        out_list.append({"c": code, "n": name, "k": kind,
                         "close": [round(s[d], 2) for d in dates]})
    out_list.sort(key=lambda x: x["c"])

    payload = {
        "meta": {"asOf": dates[-1], "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "days": len(dates), "count": len(out_list)},
        "dates": dates,
        "sh": [round(sh[d], 2) for d in dates],
        "list": out_list,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：同花顺行业板块指数 + 上证指数日线 */\n")
        f.write("window.THS_IDX = ")
        f.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")
    print("written %s (%d bytes, %d 个板块)" % (OUT, os.path.getsize(OUT), len(out_list)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
