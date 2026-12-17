# -*- coding: utf-8 -*-
"""一条命令跑完当天全部更新（本地定时任务用这个）。

    python scripts/update_all.py             # 更新全部数据
    python scripts/update_all.py --push      # 更新完再推送到微信（需 PUSH_TOKEN）
    python scripts/update_all.py --skip-seats  # 跳过最慢的席位持仓（约 3 分钟）

顺序：宽度(TRIN/MCL) -> 板块资金流 -> 期权 PCR -> 资金分层 -> 席位持仓
单个步骤失败不会中断后面的步骤，最后汇总。
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pref
except Exception:  # noqa: BLE001
    pref = None

STEPS = [
    ("宽度 TRIN/MCL", ["scripts/daily_update.py"], 300),
    ("成交额相对值", ["scripts/build_turnover.py"], 120),
    ("量 TRIN", ["scripts/build_trin_vol.py", "--workers", "4"], 900),
    ("盘中快照回填", ["scripts/midday.py", "--from-minute"], 180),
    ("宽基量能分层", ["scripts/build_split.py"], 180),
    ("板块资金流", ["scripts/sectors_daily.py"], 300),
    ("板块（同花顺兜底）", ["scripts/ths_sectors.py"], 180),
    ("概念指数映射", ["scripts/ths_con_map.py"], 600),
    ("板块指数（同花顺）", ["scripts/ths_index.py"], 600),
    ("板块（新浪兜底）", ["scripts/sina_sectors.py"], 120),
    ("龙头候选", ["scripts/build_zt.py"], 180),
    ("暗盘资金", ["scripts/build_anpan.py"], 300),
    ("龙虎榜", ["scripts/build_lhb.py"], 180),
    ("大宗交易", ["scripts/build_dzjy.py"], 180),
    ("期权 PCR", ["scripts/build_pcr.py"], 600),
    ("ETF 份额", ["scripts/build_share.py"], 300),
    ("资金分层", ["scripts/build_flow.py"], 300),
    ("席位持仓", ["scripts/build_seats.py", "--days", "90"], 900),
    ("期货基差", ["scripts/build_basis.py"], 180),
    ("国债逆回购", ["scripts/build_rates.py"], 180),
]

# 东财封锁期（config.json 里 prefer_fallback + until 控制）：腾讯顶上，东财挪到最后只当补充
STEPS_FALLBACK = [
    ("宽度 TRIN/MCL（腾讯）", ["scripts/tencent_snapshot.py"], 600),
    ("成交额相对值", ["scripts/build_turnover.py"], 120),
    ("量 TRIN", ["scripts/build_trin_vol.py", "--workers", "4"], 900),
    ("盘中快照回填", ["scripts/midday.py", "--from-minute"], 180),
    ("板块（同花顺兜底）", ["scripts/ths_sectors.py"], 180),
    ("概念指数映射", ["scripts/ths_con_map.py"], 600),
    ("板块指数（同花顺）", ["scripts/ths_index.py"], 600),
    ("板块（新浪兜底）", ["scripts/sina_sectors.py"], 120),
    ("龙头候选", ["scripts/build_zt.py"], 180),
    ("暗盘资金", ["scripts/build_anpan.py"], 300),
    ("龙虎榜", ["scripts/build_lhb.py"], 180),
    ("大宗交易", ["scripts/build_dzjy.py"], 180),
    ("期权 PCR", ["scripts/build_pcr.py"], 600),
    ("ETF 份额", ["scripts/build_share.py"], 300),
    ("资金分层", ["scripts/build_flow.py"], 300),
    ("席位持仓", ["scripts/build_seats.py", "--days", "90"], 900),
    ("国债逆回购", ["scripts/build_rates.py"], 300),
    ("期货基差", ["scripts/build_basis.py"], 180),
    ("板块资金流（东财·尽力）", ["scripts/sectors_daily.py"], 300),
]

# 东财被限流时的兜底：腾讯批量行情（口径已核对：11-30 涨4958/跌525 完全一致）
FALLBACK = {
    "宽度 TRIN/MCL": ["scripts/tencent_snapshot.py"],
}


def run(args, timeout):
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    t0 = time.time()
    p = subprocess.run([PY] + args, cwd=ROOT, env=env, timeout=timeout,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace").strip().splitlines()
    tail = out[-1] if out else ""
    return p.returncode, time.time() - t0, tail


def git_publish():
    """把 data/ 的改动提交并推送。失败不抛异常，只打印。"""
    def sh(*args):
        return subprocess.run(["git"] + list(args), cwd=ROOT,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    st = sh("status", "--porcelain", "data")
    if not st.stdout.strip():
        print("    数据没有变化，跳过提交")
        return False
    sh("add", "data")
    msg = "data: %s 更新（本机定时任务）" % time.strftime("%Y-%m-%d %H:%M")
    c = sh("commit", "-m", msg)
    if c.returncode != 0:
        print("    提交失败：" + c.stdout.decode("utf-8", "replace").strip()[:200])
        return False
    for i in range(3):
        p = sh("push", "origin", "main")
        if p.returncode == 0:
            print("    已推送到 GitHub")
            return True
        print("    push 失败，10 秒后重试 %d/3" % (i + 1))
        time.sleep(10)
    print("    推送失败：" + p.stdout.decode("utf-8", "replace").strip()[:200])
    return False


def data_date(name):
    """读 data/<name> 里最新日期（asOf / dates[-1] / days[-1].date 三种格式）。"""
    p = os.path.join(ROOT, "data", name)
    try:
        s = open(p, encoding="utf-8").read()
        d = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    except Exception:  # noqa: BLE001
        return None
    m = d.get("meta") or {}
    if m.get("asOf"):
        return m["asOf"]
    if d.get("dates"):
        return d["dates"][-1]
    if d.get("days"):
        return d["days"][-1].get("date")
    return None


def already_done_today():
    """当天该有的都有了就不用再跑（任务每 30 分钟重复触发时用）。

    东财封锁期里 sectors_index 常常补不上，所以改看「宽度 + 新浪」这两个每天都能拿到的。
    """
    today = time.strftime("%Y-%m-%d")
    if pref and pref.fallback_first():
        return data_date("history.js") == today and data_date("sina_sectors.js") == today
    return data_date("history.js") == today and data_date("sectors_index.js") == today


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--push", action="store_true", help="更新完推送到微信")
    ap.add_argument("--skip-seats", action="store_true")
    ap.add_argument("--no-git", action="store_true", help="不提交推送 GitHub")
    ap.add_argument("--force", action="store_true", help="即使今天已更新过也重跑")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    if not args.force and already_done_today():
        print("今天（%s）的宽度与板块数据都已是当天，跳过更新。" % time.strftime("%Y-%m-%d"))
        print("  需要强制重跑请加 --force")
        return

    had_today = data_date("history.js") == time.strftime("%Y-%m-%d")
    fb = pref.fallback_first() if pref else False
    steps = STEPS_FALLBACK if fb else STEPS
    if fb:
        print("东财封锁期：优先用腾讯/新浪/同花顺等数据源（%s 前生效）" %
              (pref.config().get("until") if pref else ""), flush=True)
    results = []
    published_width = False
    for name, argv, timeout in steps:
        if args.skip_seats and argv[0].endswith("build_seats.py"):
            continue
        print("==> %s ..." % name, flush=True)
        try:
            code, sec, tail = run(argv, timeout)
        except subprocess.TimeoutExpired:
            code, sec, tail = -1, timeout, "超时"
        ok = code == 0
        if not ok and name in FALLBACK:
            print("    东财失败，改用腾讯数据源兜底 ...", flush=True)
            try:
                code2, sec2, tail2 = run(FALLBACK[name], timeout)
            except subprocess.TimeoutExpired:
                code2, sec2, tail2 = -1, timeout, "超时"
            if code2 == 0:
                ok, sec, tail = True, sec + sec2, "腾讯兜底：" + tail2
        print("    %s  %.1fs  %s" % ("OK" if ok else "FAIL", sec, tail), flush=True)
        results.append((name, ok, tail))
        # 宽度一算完就先发一版：后面几步（量 TRIN 要几分钟）不再拖着主页面
        if ok and not args.no_git and not published_width and name.startswith("宽度"):
            published_width = True
            try:
                git_publish()
            except Exception as exc:  # noqa: BLE001
                print("    先发一版失败（不影响后续）：%s" % exc, flush=True)

    bad = [r for r in results if not r[1]]
    print("\n完成：%d 步成功，%d 步失败" % (len(results) - len(bad), len(bad)))
    for name, _, tail in bad:
        print("  失败 %s：%s" % (name, tail))

    # 即使有步骤失败，也把已经算好的数据发上去
    if not args.no_git:
        print("\n==> 提交并推送 ...", flush=True)
        git_publish()

    if args.push and not had_today:
        print("\n==> 推送到微信 ...", flush=True)
        p = subprocess.run([PY, os.path.join(ROOT, "scripts", "push.py")], cwd=ROOT)
        if p.returncode != 0:
            print("    推送失败（检查 PUSH_TOKEN）")
    elif args.push:
        print("\n今天已经推送过一次，这次只更新数据、不重复发消息。")

    # 只要宽度（最核心的一步）成功，任务就算成功；其余失败已记录在日志里
    width_ok = all(ok for name, ok, _ in results if name.startswith("宽度"))
    if bad and not width_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
