# -*- coding: utf-8 -*-
"""每日快速更新：实时快照全市场涨跌 -> 追加当天 -> 重算指标。

用法：
    python scripts/daily_update.py             # 抓快照并更新
    python scripts/daily_update.py --page-only # 只重算页面数据（不联网）
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-only", action="store_true")
    ap.add_argument("--keep", type=int, default=180)
    args = ap.parse_args()

    csv_path = os.path.join(DATA, "breadth.csv")
    breadth = core.load_breadth(csv_path)
    live = False

    if not args.page_only:
        date, row = core.snapshot_today()
        breadth[date] = row
        core.save_breadth(csv_path, breadth)
        live = True

    core.write_page(DATA, breadth, keep=args.keep, meta={"live": live})
    last = None
    if breadth:
        last = max(breadth)
    if last:
        r = breadth[last]
        print("%s 涨%d 跌%d 涨停%d 跌停%d" % (last, r["up"], r["down"], r["limitUp"], r["limitDown"]))


if __name__ == "__main__":
    main()
