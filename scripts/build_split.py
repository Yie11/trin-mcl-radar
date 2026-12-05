# -*- coding: utf-8 -*-
"""宽基分层量能：上证50 / 沪深300 / 中证500 / 中证1000 / 国证2000 / 创业板 / 科创50
每个指数给出：涨跌幅、成交量、成交量较上一交易日的变化（放量/缩量）。
数据源：腾讯行情（东财被限流时的稳定来源）。单位：成交量=亿手，量能=%。
"""
import io
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "split.js")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

# (代码, 名称, 分组)
CODES = [
    ("sh000001", "上证指数", "total"),
    ("sh000016", "上证50", "big"),
    ("sh000300", "沪深300", "big"),
    ("sh000905", "中证500", "mid"),
    ("sh000852", "中证1000", "small"),
    ("sz399303", "国证2000", "small"),
    ("sz399006", "创业板指", "growth"),
    ("sh000688", "科创50", "growth"),
]
GROUPS = {
    "total": "全市场",
    "big": "大盘权重",
    "mid": "中盘",
    "small": "小盘",
    "growth": "成长",
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def kline(code, n=130):
    url = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq" % (code, n)
    d = json.loads(get(url).decode("utf-8", "ignore"))
    node = (d.get("data") or {}).get(code) or {}
    rows = node.get("qfqday") or node.get("day") or []
    out = []
    for r in rows:
        try:
            out.append({"d": r[0], "c": float(r[2]), "v": float(r[5])})
        except (IndexError, ValueError):
            continue
    return out


def main():
    items = []
    asof = None
    for code, name, grp in CODES:
        try:
            rows = kline(code)
        except Exception as e:  # noqa: BLE001
            sys.stderr.write("%s 抓取失败: %s\n" % (name, e))
            continue
        if len(rows) < 3:
            sys.stderr.write("%s 数据不足\n" % name)
            continue
        last, prev = rows[-1], rows[-2]
        asof = max(asof or "", last["d"])
        chg = (last["c"] / prev["c"] - 1.0) * 100 if prev["c"] else None
        volp = (last["v"] / prev["v"] - 1.0) * 100 if prev["v"] else None
        items.append({
            "c": code,
            "n": name,
            "g": grp,
            "chg": None if chg is None else round(chg, 2),
            "volp": None if volp is None else round(volp, 1),
            "vol": round(last["v"] / 1e8, 2),  # 亿手
            "d": last["d"],
        })

    order = {"total": 0, "big": 1, "mid": 2, "small": 3, "growth": 4}
    items.sort(key=lambda x: order.get(x["g"], 9))

    payload = {
        "meta": {
            "asOf": asof,
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "腾讯行情（指数日线）",
            "note": "量能 = 成交量较上一交易日的变化；红=放量、绿=缩量",
            "groups": GROUPS,
        },
        "list": items,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    body = "window.SPLIT_DATA=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";"
    tmp = OUT + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(body)
    os.replace(tmp, OUT)
    print("%s  量能拆分 %d 个指数  -> %s (%d bytes)" % (asof, len(items), OUT, len(body)))
    for it in items:
        print("  %-8s %-6s 涨跌 %6s%%  量能 %6s%%  成交量 %s 亿手" % (it["n"], GROUPS[it["g"]], it["chg"], it["volp"], it["vol"]))


if __name__ == "__main__":
    main()
