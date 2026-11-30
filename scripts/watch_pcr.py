# -*- coding: utf-8 -*-
"""守候上交所期权每日统计：一发布就重建 PCR 数据并推送。

    python scripts/watch_pcr.py --hours 4 --interval 300

上交所「期权每日统计」收盘后发布，时间不固定（有时拖到晚上 8 点半甚至次日），
这个脚本每 N 秒探一次，拿到当天数据就 build_pcr.py + git commit + git push。
"""
import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_pcr  # noqa: E402
import core  # noqa: E402

ROOT = core.ROOT
DATA = os.path.join(ROOT, "data")
PY = sys.executable


def say(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def run(args, timeout=600):
    return subprocess.run([PY] + args, cwd=ROOT, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def publish(date):
    """重建 PCR 并提交推送。"""
    say("拿到 %s 的期权数据，开始重建 pcr.js" % date)
    p = run(["scripts/build_pcr.py"])
    if p.returncode != 0:
        say("build_pcr 失败：" + p.stdout.decode("utf-8", "replace")[-300:])
        return False
    say(p.stdout.decode("utf-8", "replace").strip().splitlines()[-1])

    subprocess.run(["git", "add", "data/pcr.js"], cwd=ROOT)
    msg = "data: %s 期权 PCR（自动补抓）" % date
    c = subprocess.run(["git", "commit", "-m", msg], cwd=ROOT,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if c.returncode != 0:
        say("没有可提交的变化（可能已经补过）")
        return True
    for i in range(3):
        if subprocess.run(["git", "push", "origin", "main"], cwd=ROOT).returncode == 0:
            say("已推送")
            return True
        say("push 失败，30 秒后重试（%d/3）" % (i + 1))
        time.sleep(30)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=4)
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--date", default="")
    args = ap.parse_args()

    date = args.date or time.strftime("%Y-%m-%d")
    deadline = time.time() + args.hours * 3600
    n = 0
    say("守候 %s 的期权每日统计（每 %d 秒一次，最多 %.1f 小时）" % (date, args.interval, args.hours))
    while time.time() < deadline:
        n += 1
        try:
            rows = build_pcr.fetch_day(date)
        except Exception as e:  # noqa: BLE001
            rows = []
            say("第 %d 次：请求失败 %s" % (n, str(e)[:60]))
        else:
            if rows:
                say("第 %d 次：已发布，%d 个标的" % (n, len(rows)))
                publish(date)
                return
            say("第 %d 次：还没发布，等 %d 秒" % (n, args.interval))
        time.sleep(args.interval)
    say("超时退出：%s 的期权统计仍未发布" % date)


if __name__ == "__main__":
    main()
