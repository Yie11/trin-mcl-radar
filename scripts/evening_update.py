# -*- coding: utf-8 -*-
"""晚间补数据：15:35 那次跑完之后，还有两块数据是晚到的。

1. 期权 PCR —— 上交所的期权统计通常 18:00 之后才发布，15:35 跑的时候当天还没有；
2. 国债逆回购 GC001/GC007 —— 东财接口；被限流时就跳过，等下次；
3. 兜底：如果当天宽度还没写进 history.json（白天整条流程失败），用腾讯源补一次。

跑完若有数据变化就自动提交并推送。用法：

    python scripts/evening_update.py
    python scripts/evening_update.py --no-git   # 只更新不提交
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


def run(name, args, timeout=600):
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    t0 = time.time()
    try:
        p = subprocess.run([PY] + args, cwd=ROOT, env=env, timeout=timeout,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace").strip().splitlines()
        tail = out[-1] if out else ""
        print("  %s %s  %.0fs  %s" % ("OK  " if p.returncode == 0 else "FAIL", name, time.time() - t0, tail), flush=True)
        return p.returncode == 0
    except subprocess.TimeoutExpired:
        print("  FAIL %s  超时" % name, flush=True)
        return False


def last_history_date():
    p = os.path.join(DATA, "history.json")
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)["days"][-1]["date"]
    except Exception:  # noqa: BLE001
        return None


def today():
    return time.strftime("%Y-%m-%d")


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT).returncode


def commit_if_changed():
    if git("diff", "--quiet", "--", "data") == 0 and git("diff", "--cached", "--quiet", "--", "data") == 0:
        print("  数据没有变化，跳过提交", flush=True)
        return
    git("add", "data")
    rc = git("commit", "-m", "data: %s 晚间补数据（期权 PCR / 利率）" % today())
    if rc != 0:
        print("  commit 失败", flush=True)
        return
    for i in range(3):
        if git("push", "origin", "main") == 0:
            print("  已推送", flush=True)
            return
        print("  push 失败，30 秒后重试 (%d/3)" % (i + 1), flush=True)
        time.sleep(30)
    print("  push 连续失败，等下次", flush=True)


def sectors_asof():
    p = os.path.join(DATA, "sectors.js")
    if not os.path.exists(p):
        return None
    try:
        s = open(p, encoding="utf-8").read()
        obj = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
        return (obj.get("meta") or {}).get("asOf")
    except Exception:  # noqa: BLE001
        return None


def pcr_asof():
    """上交所期权统计发布很晚（实测 20:50 左右），用 pcr.js 的最新日期判断今天补到没有。"""
    p = os.path.join(DATA, "pcr.js")
    if not os.path.exists(p):
        return None
    try:
        s = open(p, encoding="utf-8").read()
        obj = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
        ds = obj.get("dates") or []
        return ds[-1].replace("-", "") if ds else None
    except Exception:  # noqa: BLE001
        return None


def eastmoney_ok():
    """顺手探一下东财解封没有；解封了就把板块也补上。"""
    probe = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=1"
             "&fs=m:90+t:2&fields=f12,f14")
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import core
        core._get(probe, retries=1, timeout=6)
        return True
    except Exception:  # noqa: BLE001
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-git", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    print("== 晚间补数据 %s ==" % time.strftime("%Y-%m-%d %H:%M:%S"), flush=True)

    if last_history_date() != today():
        print("  当天宽度还缺（history 最新 %s），先用腾讯源补" % last_history_date(), flush=True)
        run("腾讯宽度", ["scripts/tencent_snapshot.py"], 600)

    if eastmoney_ok():
        print("  东财已解封", flush=True)
        hist = last_history_date() or ""
        sec = sectors_asof() or ""
        if sec < hist:
            # 断档了几天：全量重抓一遍把缺口补上（1 秒/请求，约 15 分钟）
            print("  板块停在 %s，落后到 %s，补齐断档" % (sec or "无", hist), flush=True)
            run("板块资金流（补齐断档）",
                ["scripts/build_sectors.py", "--days", "60", "--refresh"], 2400)
        else:
            run("板块资金流", ["scripts/sectors_daily.py"], 600)
    else:
        print("  东财仍被封（板块/利率跳过，明晚再试）", flush=True)

    today_key = today().replace("-", "")
    if pcr_asof() == today_key:
        print("  期权 PCR 已是今天，跳过", flush=True)
    else:
        ok = run("期权 PCR", ["scripts/build_pcr.py"], 600)
        if pcr_asof() != today_key:
            print("  上交所今天的期权统计还没发布（pcr 最新 %s），稍后定时任务会再试" % (pcr_asof() or "无"), flush=True)
        elif ok:
            print("  期权 PCR 已补到 %s" % today(), flush=True)
    run("国债逆回购", ["scripts/build_rates.py"], 300)
    run("成交额相对值", ["scripts/build_turnover.py"], 120)
    run("量 TRIN", ["scripts/build_trin_vol.py", "--workers", "4"], 900)
    run("盘中快照回填", ["scripts/midday.py", "--from-minute"], 180)
    run("宽基量能分层", ["scripts/build_split.py"], 180)
    run("板块同花顺兜底", ["scripts/ths_sectors.py"], 180)
    run("板块新浪兜底", ["scripts/sina_sectors.py"], 120)
    run("ETF 份额", ["scripts/build_share.py"], 300)
    run("龙虎榜", ["scripts/build_lhb.py"], 300)
    run("大宗交易", ["scripts/build_dzjy.py"], 300)
    run("暗盘资金", ["scripts/build_anpan.py"], 300)

    if not args.no_git:
        commit_if_changed()
    print("== 结束 ==", flush=True)


if __name__ == "__main__":
    main()
