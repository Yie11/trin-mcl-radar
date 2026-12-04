# -*- coding: utf-8 -*-
"""ETF 份额变化 + 加仓指数（上交所官方每日 ETF 份额数据）

数据来源
--------
https://query.sse.com.cn/commonQuery.do
    sqlId = COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L
    STAT_DATE = 2026-12-03
返回当天全部沪市 ETF 的 TOT_VOL（单位：万份），一个交易日一条。

指标
----
份额变化(亿份) = (TOT_VOL[t] - TOT_VOL[t-1]) / 10000
加仓指数(0~100) = 近 20 日累计份额变化，在近一年里的滚动百分位，再做 3 日 EMA

    近20日[t] = Σ 份额变化[t-19..t]
    百分位[t] = 100 * (近20日[t] - min(近20日[t-249..t])) / (max - min)
    加仓指数[t] = EMA(百分位, 3)

原始数据（每日份额变化）噪声大、单日尖峰多，直接看容易被一两天的
大额申购赎回带偏；「加仓指数」把它压成 0~100 的慢变量，看的是资金
在过去一年里处于什么位置、方向有没有变。

用法
----
    python scripts/build_share.py                 # 增量：补最近 10 个交易日
    python scripts/build_share.py --days 250      # 首次回补一年
    python scripts/build_share.py --dry-run
"""
import argparse
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "etf_share.js")
CACHE = os.path.join(DATA, "sharecache")

# 沪市代表性 ETF：宽基为主，也是「国家队」常用的申购通道
CODES = [
    ("510300", "沪深300ETF"),
    ("510050", "上证50ETF"),
    ("510500", "中证500ETF"),
    ("588000", "科创50ETF"),
]

QUERY = "https://query.sse.com.cn/commonQuery.do"
PARAMS = {
    "isPagination": "true",
    "pageHelp.pageSize": "10000",
    "pageHelp.pageNo": "1",
    "pageHelp.beginPage": "1",
    "pageHelp.cacheSize": "1",
    "pageHelp.endPage": "1",
    "sqlId": "COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L",
}


def fetch_day(date):
    """返回 {code: 份额(万份)}，失败抛异常。"""
    p = dict(PARAMS)
    p["STAT_DATE"] = date
    url = QUERY + "?" + urllib.parse.urlencode(p)
    raw = core._get(url, referer="https://www.sse.com.cn/", timeout=20, retries=4)
    txt = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else raw
    obj = json.loads(txt)
    rows = obj.get("result") or []
    got = {}
    for r in rows:
        code = (r.get("SEC_CODE") or "").strip()
        if not code:
            continue
        try:
            got[code] = float(r.get("TOT_VOL") or 0)
        except (TypeError, ValueError):
            continue
    return got


def trading_days(n):
    """优先用 history.json 的交易日；没有就按工作日倒推。"""
    p = os.path.join(DATA, "history.json")
    days = []
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                days = [d["date"] for d in json.load(f)["days"]][-n:]
        except Exception:  # noqa: BLE001
            days = []
    if len(days) >= n:
        return days[-n:]
    t = time.time()
    # 历史数据不足 n 天时，用工作日补齐（节假日会返回空，后面按实际有数据的日期过滤）
    while len(days) < n:
        d = time.strftime("%Y-%m-%d", time.localtime(t))
        if time.localtime(t).tm_wday < 5 and d not in days:
            days.append(d)
        t -= 86400
    return sorted(days)[-n:]


def cache_path(date):
    return os.path.join(CACHE, date + ".json")


def cached_fetch(date):
    os.makedirs(CACHE, exist_ok=True)
    p = cache_path(date)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                got = json.load(f)
            if got:
                return got
            os.remove(p)  # 空结果多半是「当天还没发布」，删掉重抓
        except Exception:  # noqa: BLE001
            pass
    got = fetch_day(date)
    if not got:  # 没发布就别写缓存，否则晚上再跑也会命中空值
        return {}
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(got, f, ensure_ascii=False)
    os.replace(p + ".tmp", p)
    return got


def ema(vals, n):
    a = 2.0 / (n + 1)
    out = []
    prev = None
    for v in vals:
        if v is None:
            out.append(prev)
            continue
        prev = v if prev is None else prev + a * (v - prev)
        out.append(prev)
    return out


def rolling_max_ratio(vals, win=250, min_obs=60):
    """当前份额占最近 win 个观测里最高份额的比例（0~100）。"""
    out = []
    for i, v in enumerate(vals):
        if v is None:
            out.append(None)
            continue
        seg = [x for x in vals[max(0, i - win + 1):i + 1] if x is not None]
        if len(seg) < min_obs:
            out.append(None)
            continue
        mx = max(seg)
        out.append(round(100.0 * v / mx, 2) if mx > 0 else None)
    return out


def rolling_rank(vals, win=250, min_obs=20):
    """滚动百分位：当前位置在最近 win 个点里的分位（0~100）。"""
    out = []
    for i, v in enumerate(vals):
        lo = max(0, i - win + 1)
        seg = [x for x in vals[lo:i + 1] if x is not None]
        if len(seg) < min_obs or v is None:
            out.append(None)
            continue
        hi_v, lo_v = max(seg), min(seg)
        if hi_v - lo_v <= 1e-9:
            out.append(50.0)
        else:
            out.append(round(100.0 * (v - lo_v) / (hi_v - lo_v), 2))
    return out


def build(days, dry_run=False):
    per_date = {}
    for i, d in enumerate(days, 1):
        per_date[d] = cached_fetch(d)
        if i % 20 == 0 or i == len(days):
            print("  抓取 %d/%d  %s" % (i, len(days), d), flush=True)

    dates = [d for d in days if per_date.get(d)]
    out_codes = []
    for code, name in CODES:
        vol = []
        for d in dates:
            v = per_date[d].get(code)
            vol.append(None if v is None else round(v / 10000.0, 2))  # 万份 → 亿份
        # 份额变化（亿份）
        chg = [None]
        for i in range(1, len(vol)):
            if vol[i] is None or vol[i - 1] is None:
                chg.append(None)
            else:
                chg.append(round(vol[i] - vol[i - 1], 2))
        # 加仓指数 = 当前份额在近一年份额区间里的位置（0=这一年最低，100=最高），再做 3 日 EMA
        # 早先试过「用每日变化做百分位」，那是「本周加仓速度」的意思：
        # 在全年持续赎回的市场里它会常年顶在 90+，和「仓位高低」的直觉正好相反。
        idx = ema(rolling_max_ratio(vol, 250, 60), 3)
        idx = [None if v is None else round(v, 2) for v in idx]
        out_codes.append({"c": code, "n": name, "vol": vol, "chg": chg, "idx": idx})

    payload = {
        "meta": {
            "asOf": dates[-1] if dates else None,
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "unit": "亿份",
            "source": "上交所 ETF 基金规模（每日份额，TOT_VOL/10000）",
            "note": "份额变化 = 当日份额 − 前一日份额；加仓指数 = 近 20 日累计份额变化在近一年里的滚动百分位，再取 3 日 EMA（0~100，越高说明加仓速度越接近一年最猛）",
        },
        "dates": dates,
        "codes": out_codes,
    }
    if dry_run:
        for c in out_codes:
            tail = [(dates[i], c["chg"][i], c["idx"][i]) for i in range(len(dates) - 3, len(dates))]
            print(c["n"], tail)
        return payload
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("window.ETF_SHARE=")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    os.replace(tmp, OUT)
    print("saved %s  %d bytes  %d 天  %s -> %s"
          % (OUT, os.path.getsize(OUT), len(dates), dates[0], dates[-1]))
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=10, help="回补多少交易日（首次用 250）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    days = trading_days(args.days)
    # 增量模式：已有文件时只补最后几天
    if os.path.exists(OUT) and args.days <= 20:
        try:
            s = open(OUT, encoding="utf-8").read()
            old = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
            old_dates = old.get("dates") or []
            if old_dates:
                keep = [d for d in old_dates if d < days[0]]
                days = keep[-240:] + days
        except Exception:  # noqa: BLE001
            pass
    print("== ETF 份额 %d 个交易日 %s -> %s ==" % (len(days), days[0], days[-1]), flush=True)
    build(days, args.dry_run)


if __name__ == "__main__":
    main()
