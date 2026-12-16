# -*- coding: utf-8 -*-
"""龙头候选（收盘复盘）：涨停池 + 炸板池 + 跌停池 + 板块梯队 + 断板观察 + 板块情绪。

数据源：
- 东财 push2ex 涨停板行情：涨停池 / 炸板池 / 跌停池（push2 / push2his 被封时仍可用）
- 腾讯行情：断板股、昨日涨停股的当日快照
- 同花顺：个股概念（basic.10jqka.com.cn/<code>/concept.html）+ 板块资金（data/ths_sectors.js）

所属板块用同花顺概念口径（一个票可以属于多个概念），「板块梯队 / 板块情绪」的涨停家数也按概念统计，
板块净额/涨跌幅直接取同花顺同名板块，不再用东财的 hybk 行业分类。

输出：data/zt.js（前端读 window.ZT）、data/zt/<date>.json（留底）。
"""
import datetime
import io
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

DATA = os.path.join(ROOT, "data")
ZT_DIR = os.path.join(DATA, "zt")
OUT = os.path.join(DATA, "zt.js")
CONCEPT_CACHE = os.path.join(DATA, "ths_concepts.json")
UT = "7eea3edcaed734bea9cbfc24409ed989"
BASE = "https://push2ex.eastmoney.com/"
THS_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
CONCEPT_RE = re.compile(r'<td class="gnName"\s+clid="(\d+)"\s*>\s*([^<]+?)\s*</td>')


def fetch_pool(kind, date):
    path = {
        "zt": "getTopicZTPool?ut=%s&dpt=wz.ztzt&Pageindex=0&pagesize=300&sort=fbt%%3Aasc&date=%s",
        "zb": "getTopicZBPool?ut=%s&dpt=wz.ztzt&Pageindex=0&pagesize=300&sort=fbt%%3Aasc&date=%s",
        "dt": "getTopicDTPool?ut=%s&dpt=wz.ztzt&Pageindex=0&pagesize=300&sort=fund%%3Aasc&date=%s",
    }[kind] % (UT, date)
    url = BASE + path
    for attempt in range(3):
        try:
            txt = core._get(url, timeout=25)
            j = json.loads(txt)
            d = j.get("data") or {}
            return {"pool": d.get("pool") or [], "qdate": str(d.get("qdate") or "")}
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                print("  %s %s 失败：%s" % (kind, date, e))
                return None
            time.sleep(0.8 * (attempt + 1))
    return None


def trading_days():
    """本项目的交易日历（来自 data/history.js，由宽度抓取代入）。"""
    try:
        raw = io.open(os.path.join(DATA, "history.js"), encoding="utf-8").read()
        d = json.loads(raw.split("=", 1)[1].rstrip().rstrip(";"))
        return [x.get("date") for x in (d.get("days") or []) if x.get("date")]
    except Exception:  # noqa: BLE001
        return []


def prev_trading(date, days=None):
    ds = "%s-%s-%s" % (date[:4], date[4:6], date[6:8])
    cand = [x for x in (days if days is not None else trading_days()) if x < ds]
    if cand:
        d = cand[-1].replace("-", "")
        # 先读本地留底的涨停池：push2ex 的涨停池不含「炸板后回封」的票（如 603370），
        # 自己存的 data/zt/<date>.json 已经补过，更完整。
        fp = os.path.join(ZT_DIR, d + ".json")
        try:
            j = json.load(io.open(fp, encoding="utf-8"))
            zz = j.get("zt") or []
            if zz:
                return d, zz
        except Exception:  # noqa: BLE001
            pass
        for _ in range(3):
            r = fetch_pool("zt", d)
            if r and r["pool"]:
                return d, r["pool"]
            time.sleep(0.6)
    return None, []


def tx_quotes(codes):
    """腾讯批量行情：涨跌幅/最高/最低/收盘/成交额/换手。"""
    out = {}
    for i in range(0, len(codes), 60):
        chunk = codes[i:i + 60]
        q = ",".join(("sh" if c[0] == "6" else "sz") + c for c in chunk)
        try:
            txt = core._get("https://qt.gtimg.cn/q=" + q, timeout=20)
            if isinstance(txt, bytes):
                txt = txt.decode("gbk", "ignore")
        except Exception:  # noqa: BLE001
            continue
        for seg in txt.split(";"):
            if '"' not in seg:
                continue
            f = seg.split('"')[1].split("~")
            if len(f) < 39:
                continue
            try:
                out[f[2]] = {"p": float(f[3]), "pct": float(f[32]), "high": float(f[33]),
                             "low": float(f[34]), "amt": float(f[37]) * 1e4,
                             "hs": float(f[38]) if f[38] else 0.0}
            except ValueError:
                continue
    return out


def ths_flows():
    """同花顺板块净额 / 涨跌幅（data/ths_sectors.js 最新一天）。"""
    try:
        s = open(os.path.join(DATA, "ths_sectors.js"), encoding="utf-8").read()
        d = json.loads(s.split("=", 1)[1].rstrip().rstrip(";"))
        date = d["dates"][-1]
        out = {}
        for it in d["list"]:
            net = (it.get("net") or {}).get(date)
            amt = (it.get("amt") or {}).get(date)
            chg = (it.get("chg") or {}).get(date)
            if net is None:
                continue
            out[it["n"]] = {"net": net, "amt": amt, "chg": chg}
        out["__mkt__"] = {"mkt": (d.get("meta") or {}).get("mktPct")}
        return out
    except Exception:  # noqa: BLE001
        return {}


def ths_board_names():
    """同花顺里的全部板块名（行业 + 概念，来自 data/ths_sectors.js）。"""
    try:
        s = open(os.path.join(DATA, "ths_sectors.js"), encoding="utf-8").read()
        d = json.loads(s.split("=", 1)[1].rstrip().rstrip(";"))
        return {it["n"] for it in d.get("list") or [] if it.get("n")}
    except Exception:  # noqa: BLE001
        return set()


def _ths_get(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": THS_UA,
        "Referer": "https://basic.10jqka.com.cn/",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
            return raw.decode("gbk", "ignore")
        except Exception:  # noqa: BLE001
            time.sleep(0.3 * (i + 1))
    return ""


def _fetch_concepts(code, today):
    """抓一只票的同花顺概念列表，返回 [概念名]（失败返回 None）。"""
    html = _ths_get("https://basic.10jqka.com.cn/%s/concept.html" % code)
    if not html:
        return None
    names = [m[1].strip() for m in CONCEPT_RE.findall(html) if m[1].strip()]
    return names


def load_concept_cache():
    try:
        return json.load(io.open(CONCEPT_CACHE, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def concepts_of(codes, today, boards):
    """code -> 同花顺概念（只保留能在 ths_sectors 里找到的板块名），带磁盘缓存。"""
    cache = load_concept_cache()
    codes = [c for c in dict.fromkeys(codes) if c]
    need = [c for c in codes if (cache.get(c) or {}).get("ts") != today]
    if need:
        print("  抓同花顺概念 %d 只…" % len(need))

        def work(c):
            try:
                return c, _fetch_concepts(c, today)
            except Exception:  # noqa: BLE001
                return c, None

        with ThreadPoolExecutor(max_workers=4) as ex:
            for c, names in ex.map(work, need):
                if names is None:
                    # 失败就沿用旧缓存（有的话），没有就记空，明天再试
                    old = (cache.get(c) or {}).get("names") or []
                    cache[c] = {"ts": today, "names": old}
                else:
                    cache[c] = {"ts": today, "names": names}
        try:
            json.dump(cache, io.open(CONCEPT_CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:  # noqa: BLE001
            pass
    out = {}
    for c in codes:
        names = (cache.get(c) or {}).get("names") or []
        out[c] = [n for n in names if n in boards]
    return out


def emo_score(e):
    """板块情绪分 0-100：涨停/连板/最高板 加分，炸板/跌停/昨日断板扣分。"""
    s = 0
    s += min(e["zt"], 6) * 6
    s += min(e["lb"], 4) * 5
    s += min(e["max"], 5) * 4
    zr = e.get("zbRate") or 0
    s += 10 if zr < 20 else (5 if zr < 40 else (-6 if zr >= 60 else 0))
    jjl = e.get("jjl")
    if jjl is not None:
        s += 10 if jjl >= 40 else (5 if jjl >= 20 else (-5 if jjl < 10 else 0))
    prem = e.get("prem")
    if prem is not None:
        s += 8 if prem > 2 else (4 if prem > 0 else (-6 if prem > -2 else (-10 if prem > -4 else -14)))
    s -= min(e["dt"], 3) * 6
    return max(0, min(100, s))


def main():
    os.makedirs(ZT_DIR, exist_ok=True)
    toks = [a for a in sys.argv[1:] if a.isdigit() and len(a) == 8]
    date = toks[0] if toks else time.strftime("%Y%m%d")
    print("日期", date)

    days = trading_days()
    ds = "%s-%s-%s" % (date[:4], date[4:6], date[6:8])
    if days and not days[-1] == ds and ds not in days:
        print("%s 不在交易日历里（最新交易日 %s），跳过" % (ds, days[-1]))
        return 0
    rz = fetch_pool("zt", date)
    if rz is None:
        print("涨停池失败，保留旧文件")
        return 1
    zt = rz["pool"]
    zb = (fetch_pool("zb", date) or {}).get("pool") or []
    dt = (fetch_pool("dt", date) or {}).get("pool") or []

    # 先找上一交易日：回封票要用昨日连板数推今日板数
    pdate, pzt = prev_trading(date, days)
    p_codes = {x.get("c"): (x.get("lbc") or 1) for x in pzt}

    # 东财把「炸板后回封」的票放进炸板池、不放进涨停池（如 2026-12-15 华新精科），
    # 这里按收盘涨跌停阈值把它们并进涨停池，标 refill，连板数 = 昨日连板 + 1。
    def _limit_pct(x):
        c = str(x.get("c") or "")
        n = x.get("n") or ""
        if "ST" in n.upper():
            return 4.8
        if c.startswith(("300", "301", "688", "689")):
            return 19.8
        if c.startswith(("8", "4", "92")):
            return 29.8
        return 9.8

    sealed = []
    for x in zb:
        try:
            zdp = float(x.get("zdp") or 0)
        except (TypeError, ValueError):
            zdp = 0.0
        if zdp >= _limit_pct(x):
            sealed.append(x)
    sealed_ids = set(id(x) for x in sealed)
    for x in sealed:
        c = x.get("c")
        y = dict(x)
        y["lbc"] = (p_codes.get(c) or ((x.get("zttj") or {}).get("ct") or 1)) + 1
        y["fund"] = 0
        y["refill"] = True
        y["lbt"] = 0
        y["zdp"] = float(x.get("zdp") or 0)
        zt.append(y)
    zb_open = [x for x in zb if id(x) not in sealed_ids]

    # ---- 同花顺概念（所属板块）；涨停池/炸板池/跌停池/昨日涨停 的票都抓 ----
    boards = ths_board_names()
    all_codes = [x.get("c") for x in zt] + [x.get("c") for x in zb_open] + \
                [x.get("c") for x in dt] + [x.get("c") for x in pzt]
    concepts = concepts_of(all_codes, date, boards)

    def boards_of(c):
        """这只票的同花顺概念（按名称在 ths_sectors 里的顺序），没有就回退空（后面用东财行业兜底）。"""
        return concepts.get(c) or []

    # ---- 板块梯队：按同花顺概念统计 ----
    sec = {}
    for it in zt:
        c = it.get("c")
        names = boards_of(c) or [it.get("hybk") or "其他"]
        for k in names:
            s = sec.setdefault(k, {"n": 0, "nlb": 0, "max": 0, "codes": []})
            s["n"] += 1
            lbc = it.get("lbc") or 1
            if lbc >= 2:
                s["nlb"] += 1
            s["max"] = max(s["max"], lbc)
            s["codes"].append((c, lbc, it.get("fbt") or 0))
    for s in sec.values():
        s["codes"].sort(key=lambda x: (-x[1], x[2]))
        s["rank"] = {c: i + 1 for i, (c, _, _) in enumerate(s["codes"])}

    max_lbc = max((it.get("lbc") or 1) for it in zt)
    flows = ths_flows()

    def primary_board(it):
        """选所属板块：优先「个股所属概念里今日涨停家数最多」的那个，其次资金净额大的。"""
        names = boards_of(it.get("c"))
        if not names:
            k = it.get("hybk") or "其他"
            return k
        best = None
        for k in names:
            s = sec.get(k)
            if not s:
                continue
            key = (s["n"], (flows.get(k) or {}).get("net") or 0)
            if best is None or key > best[1]:
                best = (k, key)
        return best[0] if best else names[0]

    rows = []
    for it in zt:
        c = it.get("c")
        k = primary_board(it)
        s = sec.get(k) or {"n": 1, "nlb": 0, "max": it.get("lbc") or 1,
                           "rank": {c: 1}}
        lbc = it.get("lbc") or 1
        rank = s["rank"].get(c, 99)
        fund = it.get("fund") or 0
        amt = it.get("amount") or 0
        ltsz = it.get("ltsz") or 0
        hs = it.get("hs") or 0
        fbt = it.get("fbt") or 0
        zbc = it.get("zbc") or 0
        fc = fund / amt if amt else 0
        fl = fund / ltsz if ltsz else 0

        sc = 0
        sc += 30 if rank == 1 else (18 if rank == 2 else 10)
        if lbc >= 2:
            sc += {5: 14, 4: 11, 3: 8, 2: 4}.get(min(lbc, 5), 0)
        if lbc == max_lbc and max_lbc >= 2:
            sc += 12
        sc += min(s["n"] * 3, 18)
        sc += min(s["nlb"] * 2, 6)
        sc += 8 if zbc == 0 else (4 if zbc == 1 else 0)
        if zbc >= 5:
            sc -= 8
        elif zbc >= 2:
            sc -= 4
        if it.get("refill"):
            sc -= 2
        sc += 6 if fbt and fbt <= 100000 else (3 if fbt and fbt <= 130000 else 0)
        sc += 6 if fc >= 0.10 else (3 if fc >= 0.05 else 1)
        if 5 <= hs <= 25:
            sc += 12
        elif 25 < hs <= 40:
            sc += 8
        elif hs < 5:
            sc += 4
        else:
            sc += 6
        sc += 6 if 20e8 <= ltsz <= 300e8 else 3
        yizi = bool(fbt and fbt <= 92530 and zbc == 0)
        if yizi:
            sc -= 12
        if s["n"] == 1:
            sc -= 8
        if fc < 0.02:
            sc -= 3
        sc = max(0, min(100, sc))

        tags = []
        if rank == 1 and s["n"] >= 2 and lbc >= 2:
            tags.append("身位龙")
        if lbc >= 2 and zbc >= 1:
            tags.append("换手龙")
        if ltsz >= 100e8:
            tags.append("容量中军")
        if yizi:
            tags.append("一字")
        if s["n"] == 1:
            tags.append("独苗")
        if lbc == 1:
            tags.append("首板")
        if fc >= 0.10:
            tags.append("封单强")
        if lbc == max_lbc and max_lbc >= 2:
            tags.append("市场最高板")
        if it.get("refill"):
            tags.append("回封")

        fl_info = flows.get(k) or {}
        rows.append({
            "c": c, "n": it.get("n"), "lbc": lbc, "k": k,
            "boards": boards_of(c) or [k],
            "fbt": fbt, "lbt": it.get("lbt") or 0, "zbc": zbc,
            "fund": round(fund / 1e8, 2), "fc": round(fc * 100, 2), "fl": round(fl * 100, 2),
            "amt": round(amt / 1e8, 2), "hs": round(hs, 2), "ltsz": round(ltsz / 1e8, 1),
            "secN": s["n"], "secMax": s["max"], "rank": rank,
            "net": fl_info.get("net"), "score": sc, "tags": tags,
        })
    rows.sort(key=lambda x: (-x["score"], -x["lbc"], x["fbt"]))

    # ---- 情绪 & 晋级率 ----
    p_lb = [c for c, v in p_codes.items() if v >= 2]
    p_sb = [c for c, v in p_codes.items() if v == 1]
    today_codes = {x.get("c"): (x.get("lbc") or 1) for x in zt}
    jjl = None
    if p_lb:
        got = [c for c in p_lb if c in today_codes]
        jjl = round(len(got) / len(p_lb) * 100, 1)
    sb_jjl = None
    if p_sb:
        got = [c for c in p_sb if c in today_codes and today_codes[c] >= 2]
        sb_jjl = round(len(got) / len(p_sb) * 100, 1)

    # 断板 = 昨日连板今日没封
    duan_codes = [c for c in p_lb if c not in today_codes]
    duan = []
    if duan_codes:
        qs = tx_quotes(duan_codes)
        for c in duan_codes:
            q = qs.get(c)
            prev = next((x for x in pzt if x.get("c") == c), {})
            kk = primary_board(prev) if prev else "其他"
            item = {"c": c, "n": prev.get("n"), "prevLbc": prev.get("lbc") or 1,
                    "k": kk}
            if q:
                hi, lo = q["high"], q["low"]
                item.update({
                    "pct": round(q["pct"], 2), "amt": round(q["amt"] / 1e8, 2),
                    "hs": round(q["hs"], 2),
                    "closePos": round((q["p"] - lo) / (hi - lo) * 100, 0) if hi > lo else 50,
                    "res": "回封" if q["pct"] >= 9.8 else ("收红" if q["pct"] > 0 else "收绿"),
                })
            duan.append(item)
    duan.sort(key=lambda x: (-x["prevLbc"], -(x.get("pct") or -99)))

    # 昨日涨停今日行情（整体溢价 + 板块溢价共用）
    p_q = tx_quotes([x.get("c") for x in pzt if x.get("c")])
    yest_premium = None
    if p_q:
        vals = [v["pct"] for v in p_q.values() if v.get("pct") is not None]
        if vals:
            yest_premium = round(sum(vals) / len(vals), 2)

    secs = []
    for k, s in sec.items():
        f = flows.get(k) or {}
        secs.append({"n": k, "nzt": s["n"], "nlb": s["nlb"], "max": s["max"],
                     "net": f.get("net")})
    secs.sort(key=lambda x: (-x["nzt"], -x["max"]))

    emo = {
        "zt": len(zt), "dt": len(dt), "zb": len(zb_open),
        "zbRate": round(len(zb_open) / (len(zt) + len(zb_open)) * 100, 1) if (zt or zb_open) else None,
        "maxLbc": max_lbc,
        "lianban": sum(1 for x in zt if (x.get("lbc") or 1) >= 2),
        "shouban": sum(1 for x in zt if (x.get("lbc") or 0) == 1),
        "jjl": jjl, "sbJjl": sb_jjl, "yestPremium": yest_premium,
    }

    # ---- 板块情绪（同花顺概念口径；涨停/连板/最高/炸板/跌停 + 晋级率 + 昨日涨停今日溢价 + 资金） ----
    smap = {}

    def _s(k):
        return smap.setdefault(k, {"n": k, "zt": 0, "lb": 0, "max": 0, "zb": 0, "dt": 0,
                                   "prev": 0, "prem": None, "jjl": None,
                                   "chg": None, "net": None, "amt": None, "r": None})

    def _add(k, field):
        e = _s(k)
        e[field] += 1
        return e

    for x in zt:
        lbc = x.get("lbc") or 1
        for k in (boards_of(x.get("c")) or [x.get("hybk") or "其他"]):
            e = _add(k, "zt")
            if lbc >= 2:
                e["lb"] += 1
            e["max"] = max(e["max"], lbc)
    for x in zb_open:
        for k in (boards_of(x.get("c")) or [x.get("hybk") or "其他"]):
            _add(k, "zb")
    for x in dt:
        for k in (boards_of(x.get("c")) or [x.get("hybk") or "其他"]):
            _add(k, "dt")

    p_by_sec = {}
    for x in pzt:
        for k in (boards_of(x.get("c")) or [x.get("hybk") or "其他"]):
            p_by_sec.setdefault(k, []).append((x.get("c"), x.get("lbc") or 1))
    for k, items in p_by_sec.items():
        e = _s(k)
        e["prev"] = len(items)
        vals = [p_q[c]["pct"] for c, _ in items if c in p_q]
        if vals:
            e["prem"] = round(sum(vals) / len(vals), 2)
        plb = [c for c, lb in items if lb >= 2]
        if plb:
            got = [c for c in plb if c in today_codes]
            e["jjl"] = round(len(got) / len(plb) * 100, 1)

    mkt = (flows.get("__mkt__") or {}).get("mkt")
    for k, e in smap.items():
        t = flows.get(k)
        if t:
            e["net"] = t.get("net")
            e["amt"] = t.get("amt")
            e["chg"] = t.get("chg")
            if t.get("net") is not None and t.get("amt"):
                e["r"] = round(t["net"] / t["amt"] * 100 - (mkt or 0), 2)

    for e in smap.values():
        tot = e["zt"] + e["zb"]
        e["zbRate"] = round(e["zb"] / tot * 100, 1) if tot else 0
        e["score"] = emo_score(e)

    for e in smap.values():
        sc = e["score"]
        if e["dt"] >= 2 and sc < 60:
            e["stage"] = "退潮"
        elif sc >= 75:
            e["stage"] = "高潮"
        elif sc >= 55:
            e["stage"] = "发酵"
        elif sc >= 35:
            e["stage"] = "分歧"
        else:
            e["stage"] = "退潮"
    sec_emo = sorted(smap.values(), key=lambda x: (-x["score"], -x["zt"], -x["max"]))[:14]
    sec_emo = [e for e in sec_emo if e["zt"] or e["dt"] or e["zb"]]

    # ---- 市场情绪温度 0-100 ----
    r1 = 35 * (emo["zt"] / (emo["zt"] + emo["dt"])) if (emo["zt"] + emo["dt"]) else 17.5
    r2 = 25 * (1 - (emo.get("zbRate") or 0) / 100.0)
    r3 = 20 * (min(emo["jjl"] or 0, 50) / 50.0)
    r4 = 10 * (min(emo["maxLbc"] or 0, 7) / 7.0)
    r5 = 10 * max(0.0, min(1.0, ((emo.get("yestPremium") or 0) + 5) / 10.0))
    temp = round(r1 + r2 + r3 + r4 + r5, 1)
    emo["temp"] = temp
    emo["tempLabel"] = ("情绪高潮" if temp >= 75 else "情绪发酵" if temp >= 60
                        else "分歧" if temp >= 45 else "退潮" if temp >= 30 else "冰点")

    zb_rows = []
    for it in zb_open:
        c = it.get("c")
        kk = primary_board(it) if boards_of(c) else (it.get("hybk") or "其他")
        zb_rows.append({"c": c, "n": it.get("n"), "k": kk,
                        "boards": boards_of(c) or [kk],
                        "pct": round(it.get("zdp") or 0, 2), "zbc": it.get("zbc") or 0,
                        "fbt": it.get("fbt") or 0, "amt": round((it.get("amount") or 0) / 1e8, 2),
                        "hs": round(it.get("hs") or 0, 2),
                        "lbc": (it.get("zttj") or {}).get("days") or 0})
    zb_rows.sort(key=lambda x: (-x["zbc"], -(x.get("pct") or 0)))

    payload = {
        "meta": {"date": date, "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "source": "东财涨停板行情（push2ex）+ 同花顺概念分类", "prevDate": pdate},
        "emotion": emo,
        "sectors": secs[:20],
        "zt": rows,
        "duanban": duan,
        "zb": zb_rows,
        "secEmo": sec_emo,
    }
    with open(os.path.join(ZT_DIR, date + ".json"), "w", encoding="utf-8") as f:
        json.dump({"date": date, "zt": zt, "zb": zb, "dt": dt}, f, ensure_ascii=False)
    txt = "window.ZT = " + json.dumps(payload, ensure_ascii=False) + ";\n"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(txt)
    print("龙头候选 %s：涨停 %d（最高 %d 板，连板 %d，首板 %d），炸板 %d，跌停 %d，晋级率 %s，昨涨停今日 %s"
          % (date, len(zt), max_lbc, payload["emotion"]["lianban"], payload["emotion"]["shouban"],
             len(zb), len(dt), str(jjl), str(yest_premium)))
    print("断板 %d 只，榜单前 3：%s" % (len(duan), ", ".join("%s(%d板,%.1f分)" % (x["n"], x["lbc"], x["score"]) for x in rows[:3])))
    print("saved", OUT, len(txt), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
