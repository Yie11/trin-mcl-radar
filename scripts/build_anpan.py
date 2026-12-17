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


def kline(code, n=640):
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


def chips(rows, bins=400):
    """筹码分布（同花顺/通达信式近似）：每日按换手率衰减，新成交按当日价格区间做三角分布。

    返回 {profit, avg, p5, p95, peak, close, days}，profit 为 0~1 的获利盘占比。
    纯估算模型：没有真实持仓成本数据，只用前复权日线的换手率与价格区间。
    """
    data = []
    for x in rows:
        try:
            o, c, h, l = float(x[1]), float(x[2]), float(x[3]), float(x[4])
            v = float(x[5]) if len(x) > 5 and x[5] not in ("", None) else 0.0
            turn = float(x[7]) if len(x) > 7 and x[7] not in ("", None) else 0.0
            amt = float(x[8]) if len(x) > 8 and x[8] not in ("", None) else 0.0
        except (TypeError, ValueError, IndexError):
            continue
        if h < l or c <= 0:
            continue
        data.append((c, h, l, v, turn, amt))
    if len(data) < 5:
        return None
    lo = min(d[2] for d in data)
    hi = max(d[1] for d in data)
    if hi <= lo:
        hi = lo * 1.02
    step = (hi - lo) / bins
    chip = [0.0] * bins
    started = False
    for (c, h, l, v, turn, amt) in data:
        r = min(1.0, max(0.0, turn / 100.0))
        if r <= 0:
            continue
        if v > 0 and amt > 0:
            mid = amt * 10000.0 / (v * 100.0)
        else:
            mid = (h + l + c) / 3.0
        idx = []
        wts = []
        if h <= l:
            idx = [min(bins - 1, max(0, int((mid - lo) / step)))]
            wts = [1.0]
        else:
            a = max(0, int((l - lo) / step) - 1)
            b = min(bins - 1, int((h - lo) / step) + 1)
            span = max((h - l) / 2.0, step)
            for i in range(a, b + 1):
                p = lo + (i + 0.5) * step
                w = 1.0 - abs(p - mid) / span
                if w > 0:
                    idx.append(i)
                    wts.append(w)
        ws = sum(wts)
        if ws <= 0:
            continue
        if not started:
            for i, w in zip(idx, wts):
                chip[i] = w / ws
            started = True
        else:
            for i in range(bins):
                chip[i] *= (1.0 - r)
            for i, w in zip(idx, wts):
                chip[i] += w / ws * r
    if not started:
        return None
    tot = sum(chip)
    if tot <= 0:
        return None
    close = data[-1][0]
    profit = 0.0
    avg = 0.0
    cum = 0.0
    p5 = p95 = None
    peak_i = 0
    peak_v = -1.0
    for i in range(bins):
        p = lo + (i + 0.5) * step
        w = chip[i] / tot
        if p < close:
            profit += w
        avg += w * p
        cum += w
        if p5 is None and cum >= 0.05:
            p5 = p
        if p95 is None and cum >= 0.95:
            p95 = p
        if w > peak_v:
            peak_v = w
            peak_i = i
    return dict(close=round(close, 3), profit=round(profit, 4),
                avg=round(avg, 3), p5=round(p5, 3), p95=round(p95, 3),
                peak=round(lo + (peak_i + 0.5) * step, 3), days=len(data))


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
    chs = {}

    def one(c):
        rows = kline(c)
        if not rows:
            return c, None, None
        try:
            return c, calc(rows), chips(rows)
        except Exception:
            return c, None, None

    with ThreadPoolExecutor(max_workers=4) as ex:
        for code, r, h in ex.map(one, codes):
            if r:
                res[code] = r
            if h:
                chs[code] = h
    print("  暗盘 %d 只，筹码 %d 只" % (len(res), len(chs)), flush=True)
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

    # 筹码分布（640 日窗口）：估算模型，非真实持仓成本
    cpayload = dict(
        meta=dict(date=date, generatedAt=time.strftime("%Y-%m-%d %H:%M:%S"),
                  source="腾讯日线（前复权 OHLC + 换手率）",
                  note="筹码分布为估算：每日按换手率衰减、新成交按当日价格区间三角分布；profit=获利盘占比(0~1)，avg=平均成本，p5/p95=90%成本区间，peak=筹码峰。未用任何真实持仓数据。"),
        map=chs)
    cdir = os.path.join(DATA, "chips")
    os.makedirs(cdir, exist_ok=True)
    with io.open(os.path.join(DATA, "chips.js"), "w", encoding="utf-8") as f:
        f.write("window.CHIPS=" + json.dumps(cpayload, ensure_ascii=False, separators=(",", ":")) + ";\n")
    with io.open(os.path.join(cdir, (date or "latest") + ".json"), "w", encoding="utf-8") as f:
        json.dump(cpayload, f, ensure_ascii=False)
    print("saved", OUT, "|", len(res), "只；data/chips.js |", len(chs), "只")
    return 0


if __name__ == "__main__":
    sys.exit(main())
