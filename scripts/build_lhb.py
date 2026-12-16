# -*- coding: utf-8 -*-
"""龙虎榜：东方财富 datacenter 每日明细（盘后 17~19 点出当天数据）。

说明
- 数据表 RPT_DAILYBILLBOARD_DETAILSNEW，一行 = 一只票的「一个上榜原因」；
- 同一只票可能因多个原因上榜（如「连续三个交易日涨幅偏离20%」「换手率达到20%」），
  这里保留所有行，按代码汇总出「上榜原因」列表，展示用绝对值最大的那行的金额；
- 输出 data/lhb.js（window.LHB）与 data/lhb/<日期>.json 留底。

用法：
    python scripts/build_lhb.py                 # 当天，没有数据就自动往前找最近一个有数据的交易日
    python scripts/build_lhb.py 2026-12-16      # 指定日期
"""
import json
import io
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import core  # noqa: E402

DATA = os.path.join(ROOT, "data")
LHB_DIR = os.path.join(DATA, "lhb")
OUT = os.path.join(DATA, "lhb.js")

URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_DAILYBILLBOARD_DETAILSNEW"
       "&columns=ALL&filter=(TRADE_DATE%3D%27{date}%27)&pageNumber={pn}&pageSize=500"
       "&sortColumns=BILLBOARD_NET_AMT&sortTypes=-1&source=WEB&client=WEB")


def fetch(date):
    rows = []
    pn = 1
    while True:
        j = json.loads(core._get(URL.format(date=date, pn=pn), timeout=25))
        r = j.get("result") or {}
        data = r.get("data") or []
        rows += data
        pages = r.get("pages") or 1
        if pn >= pages or not data:
            break
        pn += 1
    return rows


def _num(v, scale=1.0):
    try:
        return round(float(v) / scale, 2)
    except (TypeError, ValueError):
        return None


def aggregate(rows):
    """按代码汇总：同一只票多条上榜原因合并，金额取绝对值最大的那条。"""
    by = {}
    for r in rows:
        c = str(r.get("SECURITY_CODE") or "")
        if not c:
            continue
        net = r.get("BILLBOARD_NET_AMT") or 0
        cur = by.get(c)
        reason = (r.get("EXPLANATION") or "").strip()
        if cur is None:
            cur = {
                "c": c, "n": r.get("SECURITY_NAME_ABBR"),
                "pct": _num(r.get("CHANGE_RATE")), "close": _num(r.get("CLOSE_PRICE")),
                "net": _num(net, 1e8), "buy": _num(r.get("BILLBOARD_BUY_AMT"), 1e8),
                "sell": _num(r.get("BILLBOARD_SELL_AMT"), 1e8),
                "deal": _num(r.get("BILLBOARD_DEAL_AMT"), 1e8),
                "ratio": _num(r.get("DEAL_AMOUNT_RATIO")),
                "hs": _num(r.get("TURNOVERRATE")),
                "ltsz": _num(r.get("FREE_MARKET_CAP"), 1e8),
                "explain": (r.get("EXPLAIN") or "").strip(),
                "reasons": [reason] if reason else [],
                "_abs": abs(net),
            }
        else:
            if reason and reason not in cur["reasons"]:
                cur["reasons"].append(reason)
            if abs(net) > cur["_abs"]:
                cur.update({
                    "pct": _num(r.get("CHANGE_RATE")), "close": _num(r.get("CLOSE_PRICE")),
                    "net": _num(net, 1e8), "buy": _num(r.get("BILLBOARD_BUY_AMT"), 1e8),
                    "sell": _num(r.get("BILLBOARD_SELL_AMT"), 1e8),
                    "deal": _num(r.get("BILLBOARD_DEAL_AMT"), 1e8),
                    "ratio": _num(r.get("DEAL_AMOUNT_RATIO")),
                    "hs": _num(r.get("TURNOVERRATE")),
                    "ltsz": _num(r.get("FREE_MARKET_CAP"), 1e8),
                    "explain": (r.get("EXPLAIN") or "").strip(),
                    "_abs": abs(net),
                })
        by[c] = cur
    out = sorted(by.values(), key=lambda x: -(x["net"] or 0))
    for x in out:
        x.pop("_abs", None)
    return out


def main():
    date = None
    for a in sys.argv[1:]:
        if a[:2] == "--":
            continue
        date = a
    if date:
        dates = [date]
    else:
        dates = []
        d = time.strftime("%Y-%m-%d")
        for i in range(7):
            dates.append(d)
            t = time.strptime(d, "%Y-%m-%d")
            y = time.mktime(t) - 86400
            d = time.strftime("%Y-%m-%d", time.localtime(y))

    rows = []
    use_date = None
    for d in dates:
        try:
            rows = fetch(d)
        except Exception as e:  # noqa: BLE001
            print("  %s 抓取失败: %s" % (d, e))
            rows = []
        if rows:
            use_date = d
            break
        time.sleep(0.3)

    if not rows:
        print("龙虎榜没有数据（可能还没发布，保留旧文件）")
        return 0

    lst = aggregate(rows)
    payload = {
        "meta": {"date": use_date, "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "count": len(lst), "rows": len(rows),
                 "source": "东方财富 龙虎榜"},
        "list": lst,
    }
    os.makedirs(LHB_DIR, exist_ok=True)
    with open(os.path.join(LHB_DIR, use_date + ".json"), "w", encoding="utf-8") as f:
        json.dump({"date": use_date, "rows": rows}, f, ensure_ascii=False)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("window.LHB = " + json.dumps(payload, ensure_ascii=False) + ";\n")
    print("龙虎榜 %s：%d 只上榜（%d 行）  net top: %s" % (
        use_date, len(lst), len(rows),
        ", ".join("%s %+.2f亿" % (x["n"], x["net"]) for x in lst[:3])))
    print("saved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
