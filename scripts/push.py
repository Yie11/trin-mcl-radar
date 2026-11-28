# -*- coding: utf-8 -*-
"""把当天结果推送到手机微信（PushPlus 或 Server酱）。

用法：
    python scripts/push.py --dry-run                  # 只打印文案，不发送
    set PUSH_TOKEN=xxxxx && python scripts/push.py    # Windows 临时
    python scripts/push.py --token xxxxx              # 直接传 token
    python scripts/push.py --test                     # 发一条测试消息

token 从哪里取（按顺序）：
    1) --token 参数
    2) 环境变量 PUSH_TOKEN / PUSHPLUS_TOKEN / SERVERCHAN_KEY
    3) 项目根目录的 .push_token 文件（一行，不入库）

token 以 SCT 开头 → 走 Server酱（sctapi.ftqq.com）；
其它 → 走 PushPlus（www.pushplus.plus），支持 markdown。

可选环境变量 PAGE_URL：页面地址，会附在消息末尾当链接。
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def load_js(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return None
    try:
        s = open(p, encoding="utf-8").read()
        return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    except Exception:  # noqa: BLE001
        return None


def tail(seq, n=1):
    """取序列最后 n 个；标量原样返回。"""
    if isinstance(seq, list):
        return seq[-n:] if n > 1 else (seq[-1] if seq else None)
    return seq


def zone_trin(v):
    if v is None:
        return ""
    if v < 0.8:
        return "偏多"
    if v <= 1.2:
        return "中性"
    return "偏空"


def fmt(v, d=2):
    return "--" if v is None else ("%." + str(d) + "f") % v


def compose():
    h = load_js("history.js")
    if not h or not h.get("days"):
        raise SystemExit("没有 data/history.js，先跑 scripts/build_history.py")

    days = h["days"]
    d = days[-1]
    prev = days[-2] if len(days) > 1 else None

    title = "宽度雷达 %s｜TRIN %s %s" % (
        d["date"][5:], fmt(d.get("trin")), zone_trin(d.get("trin")))

    lines = []
    lines.append("**红盘率** %s%%　（涨 %d / 跌 %d）" % (fmt(d.get("redRate"), 1), d["up"], d["down"]))
    lines.append("**涨停 / 跌停** %d / %d　**成交额** %s 万亿" % (
        d.get("limitUp", 0), d.get("limitDown", 0),
        fmt(((d.get("upAmt") or 0) + (d.get("downAmt") or 0)) / 10000.0)))
    lines.append("")

    trin = d.get("trin")
    dt = ""
    if prev and prev.get("trin") is not None and trin is not None:
        delta = trin - prev["trin"]
        dt = "（较前日 %+.2f）" % delta
    lines.append("**TRIN %s** %s%s　家数比 %s / 金额比 %s" % (
        fmt(trin), zone_trin(trin), dt, fmt(d.get("numRatio")), fmt(d.get("amtRatio"))))

    mcl = d.get("mcl")
    mma = d.get("mma")
    zone = "多头" if (mcl or 0) > 0 else "空头"
    lines.append("**MCL %s** %s　MMA %s　ADV %d" % (fmt(mcl), zone, fmt(mma, 1), d.get("adv", 0)))
    if prev and mcl is not None and prev.get("mcl") is not None:
        lines.append("　　MCL 较前日 %+.1f，%s" % (
            mcl - prev["mcl"], "动能在修复" if mcl > prev["mcl"] else "动能在走弱"))
    lines.append("")

    # 板块：净流入前三
    sec = load_js("sectors.js")
    if sec and sec.get("list"):
        rows = []
        for it in sec["list"]:
            f = tail(it.get("f"))
            if isinstance(f, (int, float)):
                rows.append((f, it.get("n") or it.get("c")))
        rows.sort(reverse=True)
        if rows:
            top = "、".join("%s %+.0f亿" % (n, v) for v, n in rows[:3])
            lines.append("**板块净流入前三** " + top)
            bot = "、".join("%s %+.0f亿" % (n, v) for v, n in rows[-3:])
            lines.append("**净流出前三** " + bot)

    # 期权 PCR
    pcr = load_js("pcr.js")
    if pcr and isinstance(pcr.get("mkt"), dict):
        m = pcr["mkt"]

        def ratio(a, b):
            x, y = tail(m.get(a)), tail(m.get(b))
            try:
                return x / y * 100.0
            except Exception:  # noqa: BLE001
                return None

        pv, po = ratio("pv", "cv"), ratio("po", "co")
        if pv:
            lines.append("**期权 PCR** 成交量 %s / 持仓量 %s（100 = 多空均衡）" % (fmt(pv, 1), fmt(po, 1)))

    # 资金分层
    flow = load_js("flow.js")
    if flow and isinstance(flow.get("tiers"), dict):
        t = flow["tiers"]
        big, small = tail(t.get("main")), None
        if isinstance(t.get("m"), list) or isinstance(t.get("s"), list):
            mm, ss = tail(t.get("m")), tail(t.get("s"))
            if isinstance(mm, (int, float)) and isinstance(ss, (int, float)):
                small = mm + ss
        if isinstance(big, (int, float)):
            extra = "，散户 %+.0f 亿" % small if small is not None else ""
            lines.append("**大资金净流入** %+.0f 亿%s" % (big, extra))

    # 席位
    seats = load_js("seats.js")
    if seats and isinstance(seats.get("IF"), list) and seats["IF"]:
        ifv = tail(seats["IF"])
        if isinstance(ifv, (int, float)):
            lines.append("**IF 净多单** %+.0f 手（前 20 会员）" % ifv)

    url = os.environ.get("PAGE_URL", "").strip()
    if url:
        lines.append("")
        lines.append("[打开完整图表](%s)" % url)
    lines.append("")
    lines.append("> 数据：东方财富公开行情，收盘后更新。仅供个人研究，不构成投资建议。")

    return title, "\n".join(lines)


def post(url, body, headers):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:  # 4xx/5xx 也把 body 读出来，方便看服务端原因
        try:
            return e.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            raise e


def _json_or_text(raw):
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return {"code": -1, "msg": raw[:200].strip(), "errmsg": raw[:200].strip()}


def send(token, title, content):
    token = token.strip()
    if token.startswith("http"):
        # 企业微信群机器人：直接把 webhook 地址当 token
        payload = {"msgtype": "markdown",
                   "markdown": {"content": "**%s**\n%s" % (title, content)}}
        raw = post(token, json.dumps(payload, ensure_ascii=False).encode("utf-8"), {
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": UA,
        })
        j = _json_or_text(raw)
        ok = j.get("errcode") == 0
        return ok, "%s %s" % (j.get("errcode"), j.get("errmsg", ""))
    if token.upper().startswith("SCT"):
        url = "https://sctapi.ftqq.com/%s.send" % token
        body = urllib.parse.urlencode({"title": title, "desp": content}).encode("utf-8")
        raw = post(url, body, {
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "User-Agent": UA,
        })
        j = _json_or_text(raw)
        ok = j.get("code") == 0
        return ok, "%s %s" % (j.get("code"), j.get("message", ""))
    url = "https://www.pushplus.plus/send"
    payload = {"token": token, "title": title, "content": content, "template": "markdown"}
    raw = post(url, json.dumps(payload, ensure_ascii=False).encode("utf-8"), {
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": UA,
    })
    j = _json_or_text(raw)
    ok = j.get("code") == 200
    return ok, "%s %s" % (j.get("code"), j.get("msg", ""))


def pick_token(cli):
    if cli:
        return cli.strip()
    for k in ("PUSH_TOKEN", "PUSHPLUS_TOKEN", "SERVERCHAN_KEY"):
        v = os.environ.get(k, "").strip()
        if v:
            return v
    p = os.path.join(ROOT, ".push_token")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只打印，不发送")
    ap.add_argument("--test", action="store_true", help="发一条测试消息")
    ap.add_argument("--token", default="")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    if args.test:
        title, content = "宽度雷达 · 测试消息", "推送通道已打通，之后每交易日收盘后自动推送。"
    else:
        title, content = compose()

    if args.dry_run:
        print("标题:", title)
        print("-" * 40)
        print(content)
        return

    token = pick_token(args.token)
    if not token:
        print("未配置 token：设置环境变量 PUSH_TOKEN，或写入 .push_token 文件。")
        print("（也可以用 --dry-run 先看文案）")
        raise SystemExit(2)

    ok, msg = send(token, title, content)
    print(("推送成功：" if ok else "推送失败：") + msg)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
