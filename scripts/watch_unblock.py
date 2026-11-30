# -*- coding: utf-8 -*-
"""等东财解封后自动补齐当日板块与期权数据，并推送到 GitHub。

本机 IP 被东财接口限流时，手动跑会一直失败；这个脚本每 4 分钟探一次，
一旦能通了就执行：sectors_daily.py -> build_pcr.py -> git push。

用法：
    python scripts/watch_unblock.py            # 最多等 4 小时
    python scripts/watch_unblock.py --hours 8
"""
import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = core.ROOT
PROBE = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=1&po=1&np=1"
         "&fltt=2&invt=2&fid=f62&fs=m:90+t:3&fields=f12")


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)


def probe():
    try:
        core._get(PROBE, retries=1, timeout=6)
        return True
    except Exception:  # noqa: BLE001
        return False


def run(args, timeout=600):
    p = subprocess.run([sys.executable] + args, cwd=ROOT, timeout=timeout,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace").strip().splitlines()
    return p.returncode, (out[-1] if out else "")


def git(args):
    p = subprocess.run(["git"] + args, cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace").strip().splitlines()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=4.0)
    ap.add_argument("--interval", type=int, default=240)
    args = ap.parse_args()

    deadline = time.time() + args.hours * 3600
    tries = 0
    while time.time() < deadline:
        tries += 1
        if probe():
            log("东财已恢复（第 %d 次探测），开始补数据" % tries)
            code, tail = run(["scripts/sectors_daily.py"])
            log("板块: %s %s" % ("OK" if code == 0 else "FAIL", tail))
            if code != 0:
                time.sleep(60)
                continue
            code2, tail2 = run(["scripts/build_pcr.py"])
            log("PCR: %s %s" % ("OK" if code2 == 0 else "FAIL", tail2))

            git(["add", "-A"])
            c, out = git(["commit", "-m", "data: 补 2026-11-30 板块与期权数据"])
            if c == 0:
                log("已本地提交")
            else:
                log("无需提交（数据没变化）: %s" % (out[0] if out else ""))
            for i in range(1, 4):
                c, out = git(["push", "origin", "main"])
                if c == 0:
                    log("推送成功")
                    return 0
                log("推送失败，30 秒后重试 (%d/3)" % i)
                time.sleep(30)
            log("推送最终失败，请手动 git push")
            return 1

        if tries == 1 or tries % 5 == 0:
            log("第 %d 次探测：仍被封（还剩 %.0f 分钟）"
                % (tries, (deadline - time.time()) / 60))
        time.sleep(args.interval)

    log("等待超时，仍没有恢复")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
