# -*- coding: utf-8 -*-
"""新浪板块资金流（当日快照 + 最近 30 天累积）→ data/sina_sectors.js

东财 push2 被封时，板块历史拿不到，但至少能给出「今天哪些板块在进钱」，
并且每天累积一天，攒出 30 天的全口径序列当兜底。

口径提醒：新浪的「净额」= 该板块成分股的资金流入 − 流出（全部成交）；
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
KEEP = 30


def fetch(fenlei):
    req = urllib.request.Request(API % fenlei, headers={"User-Agent": UA,
                                                        "Referer": "http://finance.sina.com.cn/"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def load_old():
    if not os.path.exists(OUT):
        return None
    try:
        s = open(OUT, encoding="utf-8").read()
        return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    except Exception:  # noqa: BLE001
        return None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    today = time.strftime("%Y-%m-%d")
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

    # 累加历史：{name: {kind, net: {date: value}, chg: {date: value}}}
    hist = {}
    old = load_old()
    if old and old.get("dates") and old.get("list"):
        for it in old["list"]:
            key = it.get("n")
            if not key:
                continue
            hist[key] = {"k": it.get("k"), "net": dict(it.get("net") or {}),
                         "chg": dict(it.get("chg") or {})}
    for r in rows:
        rec = hist.setdefault(r["n"], {"k": r["k"], "net": {}, "chg": {}})
        rec["k"] = r["k"]
        rec["net"][today] = r["net"]
        rec["chg"][today] = r["chg"]

    dates = sorted({d for rec in hist.values() for d in rec["net"]})[-KEEP:]
    keep_set = set(dates)
    out_list = []
    for name, rec in hist.items():
        rec["net"] = {d: v for d, v in rec["net"].items() if d in keep_set}
        rec["chg"] = {d: v for d, v in rec["chg"].items() if d in keep_set}
        if today not in rec["net"]:
            continue  # 今天没出现的板块直接丢掉，避免列表越来越长
        out_list.append({"n": name, "k": rec["k"], "net": rec["net"], "chg": rec["chg"]})

    out_list.sort(key=lambda x: -(x["net"].get(today) or -1e9))
    payload = {
        "meta": {
            "asOf": today,
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "unit": "亿元",
            "source": "新浪财经 板块资金流（每日快照累积）",
            "note": "净额 = 板块成分股资金流入 − 流出（全部成交口径），与东财「主力净流入」不可比；只用于东财被限流时看方向。",
            "count": len(out_list),
            "days": len(dates),
        },
        "dates": dates,
        "list": out_list,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：新浪板块资金流（当日 + 最近 %d 天快照） */\n" % KEEP)
        f.write("window.SINA_SECTORS = ")
        f.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")

    top = out_list[:3]
    bot = out_list[-3:]
    print("新浪板块 %d 个，已累积 %d 天（%s ~ %s）" % (len(out_list), len(dates), dates[0], dates[-1]))
    print("  流入前三：" + "、".join("%s %+.0f亿" % (r["n"], r["net"][today]) for r in top))
    print("  流出前三：" + "、".join("%s %+.0f亿" % (r["n"], r["net"][today]) for r in bot))
    print("written %s (%d bytes)" % (OUT, os.path.getsize(OUT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
