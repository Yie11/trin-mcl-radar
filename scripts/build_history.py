# -*- coding: utf-8 -*-
"""全量回补历史宽度（首次使用跑一次即可，约 5-10 分钟）。

用法：
    python scripts/build_history.py            # 回补 260 个交易日
    python scripts/build_history.py --days 120 --workers 24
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
    ap.add_argument("--days", type=int, default=260, help="每只股票取多少个交易日")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--keep", type=int, default=180, help="页面展示多少个交易日")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    csv_path = os.path.join(DATA, "breadth.csv")
    old = core.load_breadth(csv_path)
    if old:
        print("已有历史 %d 天，将合并" % len(old))

    stocks = core.fetch_stock_list()
    breadth = core.build_breadth(stocks, days=args.days, workers=args.workers)

    merged = dict(old)
    merged.update(breadth)
    core.save_breadth(csv_path, merged)
    print("breadth.csv 已更新，共 %d 天" % len(merged))

    core.write_page(DATA, merged, keep=args.keep)


if __name__ == "__main__":
    main()
