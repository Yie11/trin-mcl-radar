# -*- coding: utf-8 -*-
"""东财解封后补齐板块资金流断档。开着手机热点时双击 fix_sectors.bat 即可。

流程：
  1. 探测 push2 是否解封（解封才继续，避免又被计一次风控）；
  2. 全量重抓板块资金流（992 个板块 × 60 天，1 秒/请求，约 10-15 分钟）；
  3. 有变化就提交并推送 GitHub。

用法：
    python scripts/backfill_sectors.py
    python scripts/backfill_sectors.py --days 60 --no-git
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
DATA = os.path.join(ROOT, "data")


def log(msg):
    print(msg, flush=True)


def eastmoney_ok():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import core
    try:
        core._get("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=1"
                  "&fs=m:90+t:2&fields=f12,f14", retries=1, timeout=8)
        return True
    except Exception:  # noqa: BLE001
        return False


def asof(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return "?"
    s = open(p, encoding="utf-8").read()
    try:
        obj = json.loads(s)
    except Exception:  # noqa: BLE001
        obj = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    last = (obj.get("meta") or {}).get("asOf")
    if not last and obj.get("dates"):
        last = obj["dates"][-1]
    if not last and obj.get("days"):
        last = obj["days"][-1].get("date")
    return last or "?"


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--no-git", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    log("== 板块断档补齐 %s ==" % time.strftime("%Y-%m-%d %H:%M:%S"))
    log("  当前板块数据截至 %s，宽度截至 %s" % (asof("sectors.js"), asof("history.json")))

    if not eastmoney_ok():
        log("  东财还是封着，先别试了（频繁探测会让封禁更久）")
        log("  等会儿再试，或者换个网络（手机热点 / 重启路由器）")
        return 2

    log("  东财已解封，开始全量重抓（约 10-15 分钟，别关窗口）...")
    t0 = time.time()
    p = subprocess.run([PY, "-u", os.path.join("scripts", "build_sectors.py"),
                        "--days", str(args.days), "--refresh"], cwd=ROOT)
    if p.returncode != 0:
        log("  抓取失败，未提交")
        return 1
    log("  抓取完成，用时 %.0fs" % (time.time() - t0))

    if args.no_git:
        return 0

    if not git("status", "--porcelain", "data").stdout.strip():
        log("  数据和线上一致，无需提交")
        return 0
    git("add", "data")
    git("commit", "-m", "data: 补齐板块资金流断档（截至 %s）" % asof("sectors.js"))
    for i in range(3):
        if git("push", "origin", "main").returncode == 0:
            log("  已推送到 GitHub：%s" % asof("sectors.js"))
            return 0
        log("  push 失败，10 秒后重试（%d/3）" % (i + 1))
        time.sleep(10)
    log("  推送失败，稍后手动跑一次 git push")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
