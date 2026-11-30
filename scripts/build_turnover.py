# -*- coding: utf-8 -*-
"""成交额相对值：总成交额 / 上证 / 深证 的「较上日」变化（%）。

数据源：同花顺日线（不依赖东财，避免被限流）
    上证综指 zs_1A0001，深证综指 zs_399106
    每条日线：日期,开,高,低,收,成交量,成交额(元),...

口径：
    上证成交额 = 上证综指成交额
    深证成交额 = 深证综指成交额
    总成交额   = 两者相加
    相对值     = (当日 − 上一交易日) ÷ 上一交易日 × 100

输出 data/turnover.js：{ meta, dates, total, sh, sz, amt:{total,sh,sz} }

    python scripts/build_turnover.py --days 120
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = core.ROOT
DATA = os.path.join(ROOT, "data")

THS = "http://d.10jqka.com.cn/v6/line/zs_%s/01/last.js"
IDX = [("sh", "1A0001"), ("sz", "399106")]  # 上证综指 / 深证综指
REFERER = "http://stockpage.10jqka.com.cn/"


def fetch_rows(ths_code):
    """返回 [(date, 收盘, 成交额元)]，按时间升序。"""
    raw = core._get(THS % ths_code, referer=REFERER, timeout=20).decode("utf-8", "replace")
    body = raw[raw.index("(") + 1:raw.rindex(")")]
    obj = json.loads(body)
    out = []
    for line in (obj.get("data") or "").split(";"):
        p = line.split(",")
        if len(p) < 7:
            continue
        try:
            d = p[0]
            if len(d) == 8 and d.isdigit():
                d = "%s-%s-%s" % (d[:4], d[4:6], d[6:8])
            out.append((d, float(p[4]), float(p[6])))
        except ValueError:
            continue
    out.sort()
    return out


def fetch_close(ths_code):
    """返回 {date: 收盘}，给别的脚本补指数收盘用。"""
    return {d: c for d, c, _a in fetch_rows(ths_code)}


def fetch_amount(ths_code):
    """返回 [(date, 成交额元)]，按时间升序。"""
    return [(d, a) for d, _c, a in fetch_rows(ths_code)]


def pct_series(vals):
    out = [None]
    for i in range(1, len(vals)):
        prev = vals[i - 1]
        out.append(round((vals[i] - prev) / prev * 100, 2) if prev else None)
    return out


TX = "https://qt.gtimg.cn/q="


def fetch_tencent_latest(tx_code):
    """腾讯实时行情里取 (日期, 成交额元)。同花顺日线当天常常还没刷，用这个补最新一天。"""
    raw = core._get(TX + tx_code, referer="https://gu.qq.com/", timeout=15).decode("gbk", "replace")
    if '"' not in raw:
        return None, None
    f = raw.split('"')[1].split("~")
    if len(f) < 38:
        return None, None
    try:
        t = f[30]
        d = "%s-%s-%s" % (t[:4], t[4:6], t[6:8])
        return d, float(f[37]) * 1e4  # 万元 -> 元
    except (ValueError, IndexError):
        return None, None


def build(days=120):
    sh = dict(fetch_amount(IDX[0][1]))
    sz = dict(fetch_amount(IDX[1][1]))
    # 同花顺落后时，用腾讯行情把最新一个交易日补上
    for tx_code, series in (("sh000001", sh), ("sz399106", sz)):
        try:
            d, amt = fetch_tencent_latest(tx_code)
        except Exception:  # noqa: BLE001
            continue
        if d and amt and d > (max(series) if series else ""):
            series[d] = amt
    dates = sorted(set(sh) & set(sz))[-days:]
    amt_sh = [round(sh[d] / 1e8, 1) for d in dates]
    amt_sz = [round(sz[d] / 1e8, 1) for d in dates]
    amt_total = [round(a + b, 1) for a, b in zip(amt_sh, amt_sz)]
    return {
        "meta": {
            "asOf": dates[-1],
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "unit": "亿元",
            "note": "相对值 = (今日成交额 − 上一交易日成交额) ÷ 上一交易日成交额 × 100",
            "source": "同花顺指数日线（上证综指 / 深证综指）",
        },
        "dates": dates,
        "total": pct_series(amt_total),
        "sh": pct_series(amt_sh),
        "sz": pct_series(amt_sz),
        "amt": {"total": amt_total, "sh": amt_sh, "sz": amt_sz},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=120)
    ap.add_argument("--out", default=os.path.join(DATA, "turnover.js"))
    args = ap.parse_args()

    payload = build(args.days)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("window.TURNOVER_DATA=")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    last = payload["dates"][-1]
    print("%s 总成交 %.0f 亿（沪 %.0f / 深 %.0f），较上日 %+.1f%%  -> %s (%.0fKB)"
          % (last, payload["amt"]["total"][-1], payload["amt"]["sh"][-1], payload["amt"]["sz"][-1],
             payload["total"][-1] or 0, args.out, os.path.getsize(args.out) / 1024.0))


if __name__ == "__main__":
    main()
