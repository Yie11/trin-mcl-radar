# -*- coding: utf-8 -*-
"""新浪板块资金流（当日快照）→ data/sina_sectors.js

东财 push2 被封时，板块历史拿不到，但至少能给出「今天哪些板块在进钱」。
口径提醒：新浪的「净额」= 该板块成分股的资金流入 − 流出，按全部成交计算；
东财的「主力净流入」只算大单/超大单。两者不可直接比较，只作当日参考。
"""
import io
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "sina_sectors.js")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"
API = ("http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
       "MoneyFlow.ssl_bkzj_bk?page=1&num=500&sort=netamount&asc=0&fenlei=%d")


def fetch(fenlei):
    req = urllib.request.Request(API % fenlei, headers={"User-Agent": UA,
                                                        "Referer": "http://finance.sina.com.cn/"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    rows = []
    for fenlei, kind in ((0, "行业"), (1, "概念")):
        try:
            data = fetch(fenlei)
        except Exception as e:  # noqa: BLE001
            print("  %s板块抓取失败：%s" % (kind, e))
            continue
        for it in data:
            try:
                net = float(it.get("netamount") or 0) / 1e8
            except (TypeError, ValueError):
                continue
            name = (it.get("name") or "").strip()
            if not name:
                continue
            try:
                chg = float(it.get("avg_changeratio") or 0) * 100
            except (TypeError, ValueError):
                chg = None
            rows.append({"n": name, "k": kind, "net": round(net, 2),
                         "chg": None if chg is None else round(chg, 2)})
    if not rows:
        print("没有拿到数据，保留旧文件")
        return 1
    rows.sort(key=lambda x: -x["net"])
    payload = {
        "meta": {
            "asOf": time.strftime("%Y-%m-%d"),
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "unit": "亿元",
            "source": "新浪财经 板块资金流（当日快照）",
            "note": "净额 = 板块成分股资金流入 − 流出（全部成交口径），与东财「主力净流入」不可比；只用于东财被限流时看当天方向。",
            "count": len(rows),
        },
        "list": rows,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：新浪板块资金流当日快照（东财封禁时的兜底） */\n")
        f.write("window.SINA_SECTORS = ")
        f.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")
    top = rows[:3]
    bot = rows[-3:]
    print("新浪板块 %d 个，asOf %s" % (len(rows), payload["meta"]["asOf"]))
    print("  流入前三：" + "、".join("%s %+.0f亿" % (r["n"], r["net"]) for r in top))
    print("  流出前三：" + "、".join("%s %+.0f亿" % (r["n"], r["net"]) for r in bot))
    print("written %s (%d bytes)" % (OUT, os.path.getsize(OUT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
