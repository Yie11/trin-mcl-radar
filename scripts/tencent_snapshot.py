# -*- coding: utf-8 -*-
"""腾讯行情兜底：东方财富接口被封/限流时，用腾讯批量行情算当天的宽度。

原理：腾讯 `qt.gtimg.cn/q=` 支持一次查 60 只股票的完整快照（涨跌幅、成交额、现价），
全市场约 100 个请求，比东财逐个板块/逐个股票省得多，而且对家宽 IP 基本不封。

用法：
    python scripts/tencent_snapshot.py            # 抓当天快照 -> breadth.csv -> 页面
    python scripts/tencent_snapshot.py --dry-run  # 只打印统计，不写文件
"""
import argparse
import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = core.ROOT
DATA = os.path.join(ROOT, "data")
KCACHE = os.path.join(DATA, "kcache")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
QUOTE = "https://qt.gtimg.cn/q="
INDEX = "https://qt.gtimg.cn/q=sh000001"
BATCH = 60


def _get(url):
    for i in range(3):
        try:
            return core._get(url, referer="https://gu.qq.com/", timeout=15).decode("gbk", "replace")
        except Exception:  # noqa: BLE001
            if i == 2:
                raise
            time.sleep(1 + i)


def universe():
    """从日K缓存里取股票代码（文件名形如 1.600000.260.v2.gz）。"""
    out = []
    for p in glob.glob(os.path.join(KCACHE, "*.v2.gz")):
        try:
            market, code, _days = os.path.basename(p).split(".")[:3]
        except ValueError:
            continue
        out.append((code, int(market)))
    return out


def tencent_code(code, market):
    if code.startswith(("8", "4", "920")):
        return "bj" + code
    return ("sh" if market == 1 else "sz") + code


def market_date():
    s = _get(INDEX)
    for part in s.split('"'):
        f = part.split("~")
        if len(f) > 30 and len(f[30]) >= 8 and f[30].isdigit():
            t = f[30]
            return "%s-%s-%s" % (t[:4], t[4:6], t[6:8])
    return time.strftime("%Y-%m-%d")


def snapshot(codes, log=print):
    up = down = flat = 0
    up_amt = down_amt = 0.0
    lim_up = lim_down = 0
    total = 0
    for i in range(0, len(codes), BATCH):
        chunk = codes[i:i + BATCH]
        q = ",".join(tencent_code(c, m) for c, m in chunk)
        try:
            s = _get(QUOTE + q)
        except Exception as e:  # noqa: BLE001
            log("  批次 %d 失败：%s" % (i // BATCH, str(e)[:60]))
            continue
        for seg in s.split(";"):
            if '"' not in seg:
                continue
            body = seg.split('"')[1]
            f = body.split("~")
            if len(f) < 38:
                continue
            try:
                price = float(f[3])
                pct = float(f[32])
                amt = float(f[37]) * 1e4  # 万元 -> 元
            except ValueError:
                continue
            if price <= 0:  # 停牌/退市
                continue
            if amt <= 0:  # 当天没成交（停牌），东财口径里也不算进涨跌家数
                continue
            code = f[2]
            name = f[1]
            total += 1
            if pct > 0:
                up += 1
                up_amt += amt
            elif pct < 0:
                down += 1
                down_amt += amt
            else:
                flat += 1
            thr = core.limit_threshold(code, name)
            if pct >= thr - 0.25:
                lim_up += 1
            elif pct <= -(thr - 0.25):
                lim_down += 1
        if (i // BATCH) % 20 == 0:
            log("  进度 %d/%d 只（涨 %d / 跌 %d）" % (min(i + BATCH, len(codes)), len(codes), up, down))
        time.sleep(0.25)
    log("汇总：%d 只有效，涨 %d / 跌 %d / 平 %d，涨停 %d / 跌停 %d"
        % (total, up, down, flat, lim_up, lim_down))
    return {
        "up": up, "down": down, "flat": flat,
        "upAmt": round(up_amt, 2), "downAmt": round(down_amt, 2),
        "limitUp": lim_up, "limitDown": lim_down,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="只测前 N 只")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    codes = universe()
    if not codes:
        raise SystemExit("没有 data/kcache，先用东财跑一次 build_history.py 生成股票清单")
    if args.limit:
        codes = codes[:args.limit]
    print("股票池 %d 只（来自日K缓存），约 %d 个请求" % (len(codes), (len(codes) + BATCH - 1) // BATCH))

    t0 = time.time()
    row = snapshot(codes)
    date = market_date()
    print("交易日 %s，用时 %.0fs" % (date, time.time() - t0))

    if args.dry_run:
        print("dry-run：不写文件")
        return

    csv_path = os.path.join(DATA, "breadth.csv")
    breadth = core.load_breadth(csv_path)
    breadth[date] = row
    core.save_breadth(csv_path, breadth)
    core.write_page(DATA, breadth, keep=180)
    up, dn = row["up"], row["down"]
    print("已写入 %s：涨 %d 跌 %d，家数比 %.2f，金额比 %.2f，TRIN %.3f"
          % (date, up, dn, up / max(dn, 1), row["upAmt"] / max(row["downAmt"], 1),
             (up / max(dn, 1)) / max(row["upAmt"] / max(row["downAmt"], 1), 1e-9)))


if __name__ == "__main__":
    main()
