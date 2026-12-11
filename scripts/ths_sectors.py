# -*- coding: utf-8 -*-
"""同花顺板块资金流（当日快照 + 最近 30 天累积）→ data/ths_sectors.js

东财 push2 被限流时，用同花顺的行业/概念资金流表顶上。
口径：净额 = 该板块成分股的资金流入 − 流出（全部成交口径，单位 亿元），
与东财「主力净流入」（只算大单/超大单）不同，看方向可以，别和东财数字硬比。
"""
import gzip
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "ths_sectors.js")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = {
    "行业": ("https://data.10jqka.com.cn/funds/hyzjl/",
             "https://data.10jqka.com.cn/funds/hyzjl/field/tradezdf/order/desc/page/%d/ajax/1/free/1/"),
    "概念": ("https://data.10jqka.com.cn/funds/gnzjl/",
             "https://data.10jqka.com.cn/funds/gnzjl/field/tradezdf/order/desc/page/%d/ajax/1/free/1/"),
}
KEEP = 30
# 这些「概念」其实是交易制度/指数成分/资金通道，不是题材，混在题材里没意义
SKIP = set("融资融券 转融券 深股通 沪股通 含H股 含B股 MSCI概念 标普道琼斯A股 基金重仓 机构重仓 "
           "预盈预增 预亏预减 高送转 股权转让 参股银行 参股保险 参股券商 参股期货 参股新三板 "
           "创业板综 昨日涨停 昨日连板 昨日触板 次新股 富时罗素 养老金 社保重仓 QFII重仓 "
           "破净股 低价股 举牌 增持回购 股权激励 融资融券标的".split())
CMAP = {}
JAR = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(JAR))


def get(url, ref):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": ref, "Accept-Encoding": "gzip, deflate",
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    with OPENER.open(req, timeout=15) as r:
        raw = r.read()
        if "gzip" in (r.headers.get("Content-Encoding") or ""):
            raw = gzip.decompress(raw)
    return raw.decode("gbk", "replace")


def table_rows(html):
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        tds = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in tds]
        if cells and re.match(r"^\d+$", cells[0]):
            out.append(cells)
    return out


def num(text):
    m = re.search(r"-?\d+(?:\.\d+)?", (text or "").replace(",", ""))
    return float(m.group(0)) if m else None


def fetch_kind(kind):
    page_url, ajax = BASE[kind]
    rows = {}
    try:
        html = get(page_url, "https://data.10jqka.com.cn/")
        for r in table_rows(html):
            rows[r[1]] = r
    except Exception as e:  # noqa: BLE001
        print("  %s首页失败：%s" % (kind, e))
    for page in range(2, 12):
        try:
            html = get(ajax % page, page_url)
        except Exception as e:  # noqa: BLE001
            if page == 2:
                print("  %s第 %d 页失败：%s" % (kind, page, e))
            break
        got = table_rows(html)
        if not got:
            break
        for r in got:
            rows[r[1]] = r
        time.sleep(0.6)
    return rows


BOARD_MAP = os.path.join(ROOT, "data", "ths_boards.json")


def code_map():
    try:
        d = json.load(open(BOARD_MAP, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    m = {}
    for k in ("ind", "con"):
        for it in d.get(k) or []:
            m[(it.get("n") or "").strip()] = it.get("c")
    return m


def load_old():
    if not os.path.exists(OUT):
        return None
    try:
        s = open(OUT, encoding="utf-8").read()
        return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    except Exception:  # noqa: BLE001
        return None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    CMAP.update(code_map())
    today = time.strftime("%Y-%m-%d")
    rows = []
    for kind in ("行业", "概念"):
        data = fetch_kind(kind)
        print("  %s %d 个" % (kind, len(data)))
        for name, r in data.items():
            net = num(r[6]) if len(r) > 6 else None
            chg = num(r[3]) if len(r) > 3 else None
            if net is None or not name or name.strip() in SKIP:
                continue
            if re.search(r"(预增|预减|年报|中报|季报|业绩预告|扭亏|首亏|续亏)", name):
                continue
            amt = None
            if len(r) > 5:
                fin, fout = num(r[4]), num(r[5])
                if fin is not None and fout is not None:
                    amt = round(fin + fout, 2)
            rows.append({"n": name.strip(), "k": kind, "net": round(net, 2),
                         "chg": None if chg is None else round(chg, 2),
                         "amt": amt, "c": CMAP.get(name.strip())})
    if not rows:
        print("没有拿到数据，保留旧文件")
        return 1

    # 全市场净占比：行业板块互不重叠，可以加总
    mnet = sum(r["net"] for r in rows if r["k"] == "行业")
    mamt = sum((r["amt"] or 0) for r in rows if r["k"] == "行业")
    mkt_pct = round(mnet / mamt * 100, 4) if mamt else None

    hist = {}
    old = load_old()
    if old and old.get("list"):
        for it in old["list"]:
            if it.get("n"):
                hist[it["n"]] = {"k": it.get("k"), "net": dict(it.get("net") or {}),
                                 "chg": dict(it.get("chg") or {}),
                                 "amt": dict(it.get("amt") or {})}
    for r in rows:
        rec = hist.setdefault(r["n"], {"k": r["k"], "net": {}, "chg": {}, "amt": {}})
        rec["k"] = r["k"]
        rec["net"][today] = r["net"]
        rec["chg"][today] = r["chg"]
        if r.get("amt"):
            rec["amt"][today] = r["amt"]

    dates = sorted({d for rec in hist.values() for d in rec["net"]})[-KEEP:]
    keep = set(dates)
    out_list = []
    seen = set()
    for r in rows:
        name = r["n"]
        if name in seen:
            continue
        seen.add(name)
        rec = hist.get(name) or {"k": r["k"], "net": {}, "chg": {}}
        net = {d: v for d, v in (rec.get("net") or {}).items() if d in keep}
        chg = {d: v for d, v in (rec.get("chg") or {}).items() if d in keep}
        amt = {d: v for d, v in (rec.get("amt") or {}).items() if d in keep}
        net[today] = r["net"]
        chg[today] = r["chg"]
        if r.get("amt"):
            amt[today] = r["amt"]
        out_list.append({"n": name, "k": r["k"], "c": r.get("c"), "net": net,
                         "chg": chg, "amt": amt})
    out_list.sort(key=lambda x: -(x["net"].get(today) or -1e9))

    payload = {
        "meta": {
            "asOf": today,
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "unit": "亿元",
            "source": "同花顺 板块资金流（每日快照累积）",
            "note": "净额 = 板块成分股流入 − 流出（全部成交口径），与东财「主力净流入」不可直接比较。",
            "count": len(out_list),
            "mktPct": mkt_pct,
            "days": len(dates),
        },
        "dates": dates,
        "mktPct": mkt_pct,
        "list": out_list,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write("/* 自动生成：同花顺板块资金流（当日 + 最近 %d 天快照） */\n" % KEEP)
        f.write("window.THS_SECTORS = ")
        f.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        f.write(";\n")

    top = out_list[:3]
    bot = out_list[-3:]
    print("同花顺板块 %d 个，已累积 %d 天（%s ~ %s）" % (len(out_list), len(dates), dates[0], dates[-1]))
    print("  流入前三：" + "、".join("%s %+.1f亿" % (r["n"], r["net"][today]) for r in top))
    print("  流出前三：" + "、".join("%s %+.1f亿" % (r["n"], r["net"][today]) for r in bot))
    print("written %s (%d bytes)" % (OUT, os.path.getsize(OUT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
