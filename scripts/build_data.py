# -*- coding: utf-8 -*-
"""抓取全A股历史日K -> 汇总每日涨跌家数/成交额 -> 计算 TRIN、MCL -> 输出前端数据文件。"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=260, help="每只股票取多少个交易日")
    ap.add_argument("--workers", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0, help="调试用：只抓前 N 只")
    ap.add_argument("--keep", type=int, default=180, help="最终保留多少个交易日")
    ap.add_argument("--fast", type=int, default=19, help="MCL 快线 EMA 周期")
    ap.add_argument("--slow", type=int, default=39, help="MCL 慢线 EMA 周期")
    args = ap.parse_args()

    os.makedirs(DATA, exist_ok=True)
    csv_path = os.path.join(DATA, "breadth.csv")
    old = core.load_breadth(csv_path)
    if old:
        print("已有历史 %d 天" % len(old))

    stocks = core.fetch_stock_list()
    if args.limit:
        stocks = stocks[: args.limit]
        print("调试模式：只抓 %d 只" % len(stocks))

    breadth = core.build_breadth(stocks, days=args.days, workers=args.workers)

    # 合并：新抓到的覆盖旧数据，但旧数据里缺失的日期保留
    merged = dict(old)
    merged.update(breadth)
    core.save_breadth(csv_path, merged)

    rows = [dict(date=d, **merged[d]) for d in sorted(merged)]
    rows = [r for r in rows if (r["up"] + r["down"]) >= 100]  # 过滤掉停市/异常日
    rows = rows[-args.keep:]

    days = core.compute_indicators(rows, fast=args.fast, slow=args.slow)
    payload = {
        "meta": {
            "title": "A股宽度雷达",
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "universe": "沪深京A股（含ST，剔除停牌）",
            "days": len(days),
            "params": {"fast": args.fast, "slow": args.slow},
            "source": "东方财富公开行情",
        },
        "days": days,
    }
    with open(os.path.join(DATA, "history.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(DATA, "history.js"), "w", encoding="utf-8") as f:
        f.write("window.RADAR_DATA=")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    print("已输出 %d 天数据 -> data/history.js" % len(days))
    if days:
        last = days[-1]
        print("最新 %s: 涨%d 跌%d 平%d 红盘率%.1f%% TRIN %.2f ADV %d MCL %.2f MMA %.2f"
              % (last["date"], last["up"], last["down"], last["flat"], last["redRate"],
                 last["trin"], last["adv"], last["mcl"], last["mma"]))


if __name__ == "__main__":
    main()
