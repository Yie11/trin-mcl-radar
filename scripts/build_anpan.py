# -*- coding: utf-8 -*-
"""暗盘资金（通达信公式的免费日线复刻）。

公式（来自用户截图）：
    A1:=(OPEN-REF(CLOSE,1))/REF(CLOSE,1);
    A2:=(CLOSE-OPEN)/OPEN; A3:=(HIGH-OPEN)/OPEN;
    A4:=(CLOSE-HIGH)/HIGH; A5:=(LOW-OPEN)/OPEN;
    A6:=(CLOSE-LOW)/LOW; A7:=A1+A2+A3+A4+A5+A6;
    A8:=IF(A7>=1,0.8,A7);
    A9:=IF(A8>0,AMO*A8,(AMO-2)*A8)/100000000;
    A10:=REF(A9,1)+REF(A9,2)+A9;
    M5:=EMA(A10,5); M10:=EMA(A10,20);

只用到日线 OHLC + 成交额（AMO），没有任何 L2 / 逐笔数据。
数据源：腾讯 newfqkline 前复权日线（第 9 字段为成交额，万元）。
输出 data/anpan.js（window.ANPAN）和 data/anpan/<日期>.json 留底。
"""
import gzip
import io
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
ZT_JS = os.path.join(DATA, "zt.js")
OUT = os.path.join(DATA, "anpan.js")
HIST = os.path.join(DATA, "anpan")

UA = {"User-Agent": "Mozilla/5.0"}


def _read_js(path, name):
    s = io.open(path, encoding="utf-8").read()
    i = s.index("=")
    t = s[i + 1:].strip().rstrip(";")
    return json.loads(t)


def _prefix(code):
    c = str(code)
    if c.startswith("6"):
        return "sh"
    if c.startswith("0") or c.startswith("3"):
        return "sz"
    return "bj"


def kline(code, n=200):
    sec = _prefix(code) + str(code)
    url = ("https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
           "?param=%s,day,,,%d,qfq" % (sec, n))
    req = urllib.request.Request(url, headers=UA)
    for _ in range(3):
        try:
            r = urllib.request.urlopen(req, timeout=20)
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            q = json.loads(raw.decode("utf-8"))["data"].get(sec)
            rows = (q or {}).get("qfqday") or (q or {}).get("day")
            if rows:
                return rows
        except Exception:
            time.sleep(0.6)
    return None


def _ema(vals, n):
    k = 2.0 / (n + 1)
    out = []
    prev = None
    for v in vals:
        prev = v if prev is None else v * k + prev * (1 - k)
        out.append(prev)
    return out


def calc(rows):
    """返回 {v, m5, m10, st, x(最近金叉/死叉日期), date}。"""
    a9 = []
    for i in range(1, len(rows)):
        x = rows[i]
        try:
            o, c, h, l = float(x[1]), float(x[2]), float(x[3]), float(x[4])
            v = float(x[5])
            amt = float(x[8]) if len(x) > 8 and x[8] not in ("", None) else 0.0
        except (TypeError, ValueError, IndexError):
            continue
        if v <= 0 or amt <= 0:
            continue
        pc = float(rows[i - 1][2])
        a7 = (o - pc) / pc + (c - o) / o + (h - o) / o + (c - h) / h + (l - o) / o + (c - l) / l
        a8 = 0.8 if a7 >= 1 else a7
        amo = amt * 10000.0  # 万元 -> 元
        a9.append((x[0], ((amo * a8) if a8 > 0 else ((amo - 2) * a8)) / 100000000.0))
    if len(a9) < 25:
        return None
    a10 = []
    for i in range(len(a9)):
        s = a9[i][1]
        if i >= 1:
            s += a9[i - 1][1]
        if i >= 2:
            s += a9[i - 2][1]
        a10.append((a9[i][0], s))
    vals = [x[1] for x in a10]
    m5 = _ema(vals, 5)
    m10 = _ema(vals, 20)
    st = "多头" if m5[-1] > m10[-1] else "空头"
    xd = ""
    for i in range(len(a10) - 1, max(0, len(a10) - 40), -1):
        if m5[i] > m10[i] and m5[i - 1] <= m10[i - 1]:
            st = "金叉" if i == len(a10) - 1 else st
            xd = a10[i][0]
            break
    for i in range(len(a10) - 1, max(0, len(a10) - 40), -1):
        if m5[i] < m10[i] and m5[i - 1] >= m10[i - 1]:
            if i == len(a10) - 1:
                st = "死叉"
            xd = a10[i][0]
            break
    return dict(v=round(a10[-1][1], 2), m5=round(m5[-1], 2), m10=round(m10[-1], 2),
                st=st, x=xd, date=a10[-1][0])


def main():
    if not os.path.exists(ZT_JS):
        print("没有 data/zt.js，先跑 build_zt.py")
        return 1
    z = _read_js(ZT_JS, "ZT")
    codes = set()
    for k in ("zt", "duanban", "zb"):
        for x in (z.get(k) or []):
            if x.get("c"):
                codes.add(str(x["c"]))
    codes = sorted(codes)
    print("暗盘资金：%d 只（涨停/断板/炸板）" % len(codes), flush=True)
    res = {}

    def one(c):
        rows = kline(c)
        if not rows:
            return c, None
        try:
            return c, calc(rows)
        except Exception as e:
            return c, None

    with ThreadPoolExecutor(max_workers=4) as ex:
        for code, r in ex.map(one, codes):
            if r:
                res[code] = r
    print("  取到 %d 只" % len(res), flush=True)
    date = (z.get("meta") or {}).get("date") or ""
    payload = dict(
        meta=dict(date=date, generatedAt=time.strftime("%Y-%m-%d %H:%M:%S"),
                  source="腾讯日线（前复权 OHLC + 成交额）",
                  note="通达信暗盘资金公式的日线复刻：A10=近3日形态加权成交额(亿)，M5=EMA5，M10=EMA20，金叉/死叉为当日交叉；非真实暗盘/逐笔数据。"),
        map=res)
    os.makedirs(HIST, exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("window.ANPAN=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n")
    with io.open(os.path.join(HIST, (date or "latest") + ".json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    print("saved", OUT, "|", len(res), "只")
    return 0


if __name__ == "__main__":
    sys.exit(main())
