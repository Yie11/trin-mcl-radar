# -*- coding: utf-8 -*-
"""盘中快照（腾讯 + 新浪 + 东财三源兜底），存成时间序列。

优先东财（口径最全），东财被封时自动降到腾讯行情（家数/成交额/成交量/指数）
+ 新浪板块（行业净额）。页面底部「午间资金斜率」卡读 data/midday.js。

用法：
    python scripts/midday.py             # 交易时段抓一次 + 重建页面数据
    python scripts/midday.py --force     # 非交易时段也抓（调试）
    python scripts/midday.py --rebuild   # 只用已有快照重建 data/midday.js
"""
import io
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402
import sectors_daily as sd  # noqa: E402
import sina_sectors  # noqa: E402
import tencent_snapshot as tx  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SNAP_DIR = os.path.join(DATA, "midday")
OUT = os.path.join(DATA, "midday.js")
TURNOVER = os.path.join(DATA, "turnover.js")
HISTORY = os.path.join(DATA, "history.js")

IDX = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&invt=2"
       "&secids=1.000001,0.399001,0.399006,1.000688,1.000852,1.000300,0.899050"
       "&fields=f2,f3,f6,f12,f14")

TX_IDX = "https://qt.gtimg.cn/q=sh000001,sz399001,sz399006,sh000688,sh000852,sh000300,bj899050"
TX_IDX_NAMES = ["上证", "深成", "创业板", "科创50", "中证1000", "沪深300", "北证50"]

CURVE = [(9 * 60 + 30, 0.0), (10 * 60, 0.22), (10 * 60 + 30, 0.33),
         (11 * 60, 0.40), (11 * 60 + 30, 0.45), (13 * 60 + 30, 0.62),
         (14 * 60, 0.72), (14 * 60 + 30, 0.82), (15 * 60, 1.0)]


def expected_share(minute):
    for i in range(1, len(CURVE)):
        a, fa = CURVE[i - 1]
        b, fb = CURVE[i]
        if minute <= b:
            if b == a:
                return fb
            return fa + (fb - fa) * (minute - a) / float(b - a)
    return 0.95


def jload(path):
    if not os.path.exists(path):
        return None
    s = io.open(path, encoding="utf-8").read()
    try:
        return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    except Exception:  # noqa: BLE001
        return None


def yesterday_amt(day=None):
    """上一个交易日的全天成交额。turnover.js 收盘后可能已经含今天，
    所以按日期严格取「今天之前」的最后一条，否则量能比会永远等于 1.00。"""
    t = jload(TURNOVER)
    try:
        dates = t["dates"]
        amts = t["amt"]["total"]
    except Exception:  # noqa: BLE001
        return None
    if day is None:
        h = jload(HISTORY)
        try:
            day = h["days"][-1]["date"]
        except Exception:  # noqa: BLE001
            day = None
    pick = None
    for i, d in enumerate(dates):
        if day and d >= day:
            break
        pick = i
    if pick is None:
        pick = len(dates) - 1
    try:
        return float(amts[pick])
    except Exception:  # noqa: BLE001
        return None


def breadth_east():
    up = down = flat = 0
    up_amt = down_amt = up_vol = down_vol = 0.0
    lim_up = lim_down = 0
    amt = vol = 0.0
    for diff in core._pages():
        for it in diff:
            pct = it.get("f3")
            if not isinstance(pct, (int, float)):
                continue
            a = it.get("f6") if isinstance(it.get("f6"), (int, float)) else 0.0
            v = it.get("f5") if isinstance(it.get("f5"), (int, float)) else 0.0
            amt += a
            vol += v
            code = it.get("f12") or ""
            name = it.get("f14") or ""
            if pct > 0:
                up += 1
                up_amt += a
                up_vol += v
            elif pct < 0:
                down += 1
                down_amt += a
                down_vol += v
            else:
                flat += 1
            thr = core.limit_threshold(code, name)
            if pct >= thr - 0.25:
                lim_up += 1
            elif pct <= -(thr - 0.25):
                lim_down += 1
    return {"up": up, "down": down, "flat": flat, "amt": amt, "vol": vol,
            "upAmt": up_amt, "downAmt": down_amt,
            "upVol": up_vol, "downVol": down_vol,
            "limUp": lim_up, "limDown": lim_down, "src": "东财"}


def breadth_tx(codes):
    up = down = flat = 0
    up_amt = down_amt = up_vol = down_vol = 0.0
    lim_up = lim_down = 0
    amt = vol = 0.0
    for i in range(0, len(codes), tx.BATCH):
        chunk = codes[i:i + tx.BATCH]
        q = ",".join(tx.tencent_code(c, m) for c, m in chunk)
        try:
            s = tx._get(tx.QUOTE + q)
        except Exception:  # noqa: BLE001
            continue
        for seg in s.split(";"):
            if '"' not in seg:
                continue
            f = seg.split('"')[1].split("~")
            if len(f) < 38:
                continue
            try:
                price = float(f[3])
                pct = float(f[32])
                a = float(f[37]) * 1e4
                v = float(f[36])
            except ValueError:
                continue
            if price <= 0 or a <= 0:
                continue
            amt += a
            vol += v
            code = f[2]
            name = f[1]
            if pct > 0:
                up += 1
                up_amt += a
                up_vol += v
            elif pct < 0:
                down += 1
                down_amt += a
                down_vol += v
            else:
                flat += 1
            thr = core.limit_threshold(code, name)
            if pct >= thr - 0.25:
                lim_up += 1
            elif pct <= -(thr - 0.25):
                lim_down += 1
        time.sleep(0.2)
    return {"up": up, "down": down, "flat": flat, "amt": amt, "vol": vol,
            "upAmt": up_amt, "downAmt": down_amt,
            "upVol": up_vol, "downVol": down_vol,
            "limUp": lim_up, "limDown": lim_down, "src": "腾讯"}


def indices():
    try:
        d = json.loads(core._get(IDX))
        names = {"1.000001": "上证", "0.399001": "深成", "0.399006": "创业板",
                 "1.000688": "科创50", "1.000852": "中证1000", "1.000300": "沪深300",
                 "0.899050": "北证50"}
        out = {}
        for it in (d.get("data") or {}).get("diff") or []:
            k = it.get("f12")
            if k in names:
                out[names[k]] = {"pct": it.get("f3") if isinstance(it.get("f3"), (int, float)) else None,
                                 "amt": round((it.get("f6") or 0) / 1e8, 1)}
        if len(out) >= 5:
            return out
    except Exception:  # noqa: BLE001
        pass
    out = {}
    try:
        s = tx._get(TX_IDX)
        for i, seg in enumerate(s.split(";")):
            if '"' not in seg:
                continue
            f = seg.split('"')[1].split("~")
            if len(f) < 38 or i >= len(TX_IDX_NAMES):
                continue
            try:
                out[TX_IDX_NAMES[i]] = {"pct": float(f[32]),
                                        "amt": round(float(f[37]) / 1e4, 1)}
            except ValueError:
                continue
    except Exception:  # noqa: BLE001
        pass
    return out


def sectors():
    """返回 (行业板块净额 list, 数据源)。东财优先，失败切新浪。"""
    try:
        bs = sd.fetch_boards(log=lambda *a: None)
        rows = [{"n": b["n"], "f": round(b["flow"] / 1e8, 2), "r": b.get("ratio"),
                 "p": b.get("pct")}
                for b in bs.values() if b.get("kind") == "ind"
                and isinstance(b.get("flow"), (int, float))]
        if rows:
            rows.sort(key=lambda x: x["f"], reverse=True)
            return rows, "东财·主力净流入"
    except Exception:  # noqa: BLE001
        pass
    try:
        data = sina_sectors.fetch(0)
        rows = [{"n": it.get("name"), "f": round(float(it.get("netamount") or 0) / 1e8, 2),
                 "r": None, "p": float(it.get("avg_changeratio") or 0) * 100}
                for it in data if it.get("name")]
        rows.sort(key=lambda x: x["f"], reverse=True)
        return rows, "新浪·净额(流入−流出)"
    except Exception:  # noqa: BLE001
        return [], "无"


MIN_URL = "https://web.ifzq.gtimg.cn/appstock/app/minute/query?code=%s"
SLOT_TIMES = ["10:02", "11:02", "11:32", "13:32", "14:32", "15:00"]


def minute_curve(code):
    """腾讯分时：返回 (交易日, {HHMM: (价格, 累计成交额元, 昨收)})。"""
    try:
        raw = urllib.request.urlopen(MIN_URL % code, timeout=20).read()
        d = json.loads(raw.decode("utf-8", "ignore"))
        node = d["data"][code]
        rows = node["data"]["data"] or []
        qt = node["qt"][code]
        prev = float(qt[4]) if len(qt) > 4 and qt[4] else None
        raw_date = str(node["data"].get("date") or "")
        day = raw_date[:4] + "-" + raw_date[4:6] + "-" + raw_date[6:8] if len(raw_date) == 8 else ""
    except Exception:  # noqa: BLE001
        return "", {}
    out = {}
    for row in rows:
        try:
            parts = row.split(" ")
            out[parts[0]] = (float(parts[1]), float(parts[3]), prev)
        except Exception:  # noqa: BLE001
            continue
    return day, out


def backfill_minutes(day=None):
    """把当天 5 个时点的累计成交额（两市合计）补成快照点。
    这些点只有成交额与指数涨跌，没有涨跌家数（分时接口不提供历史家数）。"""
    d_sh, sh = minute_curve("sh000001")
    d_sz, sz = minute_curve("sz399001")
    if not sh or not sz:
        return day, []
    day = d_sh or d_sz or day
    if day == "":
        return None, []
    keys = sorted(sh.keys())
    cover = keys[-1] if keys else ""
    made = []
    for hhmm in SLOT_TIMES:
        k = hhmm.replace(":", "")
        if k > cover:
            # 这个时点还没走到，不能造点
            continue
        if k not in sh or k not in sz:
            prior = [x for x in keys if x <= k]
            if not prior:
                continue
            k = prior[-1]
        p_sh, a_sh, prev_sh = sh[k]
        p_sz, a_sz, prev_sz = sz[k]
        amt = (a_sh + a_sz) / 1e8
        idx = {}
        if prev_sh:
            idx["上证"] = {"pct": round(p_sh / prev_sh * 100 - 100, 2), "amt": round(a_sh / 1e8, 1)}
        if prev_sz:
            idx["深成"] = {"pct": round(p_sz / prev_sz * 100 - 100, 2), "amt": round(a_sz / 1e8, 1)}
        made.append({"t": hhmm, "amt": round(amt, 1), "up": None, "down": None, "flat": None,
                     "trin": None, "trinv": None, "limUp": None, "limDown": None,
                     "flow": None, "idx": idx, "src": "腾讯分时", "vol": None})
    return day, made, cover


def now_point():
    """用分时数据造一个「当前这一分钟」的快照点（没有涨跌家数）。"""
    d_sh, sh = minute_curve("sh000001")
    d_sz, sz = minute_curve("sz399001")
    if not sh or not sz:
        return None, ""
    day = d_sh or d_sz
    keys = sorted(sh.keys())
    if not keys:
        return None, day
    k = keys[-1]
    if k > "1500":
        k = "1500"
    if k < "0930":
        return None, day
    a_sh = sh[k][1]
    a_sz = sz.get(k, (0, 0, None))[1]
    p_sh, _, prev_sh = sh[k]
    p_sz, _, prev_sz = sz.get(k, (0, 0, None))
    idx = {}
    if prev_sh:
        idx["上证"] = {"pct": round(p_sh / prev_sh * 100 - 100, 2), "amt": round(a_sh / 1e8, 1)}
    if prev_sz:
        idx["深成"] = {"pct": round(p_sz / prev_sz * 100 - 100, 2), "amt": round(a_sz / 1e8, 1)}
    t = k[:2] + ":" + k[2:]
    return {"t": t, "amt": round((a_sh + a_sz) / 1e8, 1), "up": None, "down": None, "flat": None,
            "trin": None, "trinv": None, "limUp": None, "limDown": None,
            "flow": None, "idx": idx, "src": "腾讯分时", "vol": None}, day


def tmin(hhmm):
    """把 HH:MM 折算成开盘后的交易分钟（午休不计）。"""
    try:
        h, m = [int(x) for x in str(hhmm).split(":")[:2]]
    except Exception:  # noqa: BLE001
        return -1
    v = h * 60 + m
    if v <= 690:
        return v - 570
    if v < 780:
        return 120
    return 120 + (v - 780)


def breadth_age(day):
    """最近一次带家数的点，距现在多少交易分钟；没有则返回 None。"""
    path = os.path.join(SNAP_DIR, day + ".json")
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    last = None
    for p in data.get("points") or []:
        if p.get("up") is not None and p.get("down") is not None:
            last = p.get("t")
    if not last:
        return None
    return tmin(time.strftime("%H:%M")) - tmin(last)


def has_breadth(day):
    path = os.path.join(SNAP_DIR, day + ".json")
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    for p in data.get("points") or []:
        if p.get("up") is not None and p.get("down") is not None:
            return True
    return False


def merge_points(day, extra, cover=None):
    path = os.path.join(SNAP_DIR, day + ".json")
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        data = {"date": day, "points": []}
    by = {}
    for p in data.get("points") or []:
        if cover and p.get("src") == "腾讯分时" and p["t"].replace(":", "") > cover:
            continue
        by[p["t"]] = p
    for p in extra:
        old = by.get(p["t"])
        if old and old.get("up") is not None:
            # 已有真实口径的完整快照，只补它缺的成交额
            old.setdefault("amt", p["amt"])
            old.setdefault("idx", p["idx"])
            continue
        by[p["t"]] = p
    data["points"] = [by[k] for k in sorted(by)]
    os.makedirs(SNAP_DIR, exist_ok=True)
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return len(data["points"])


def snapshot():
    b = None
    try:
        b = breadth_east()
    except Exception:  # noqa: BLE001
        b = None
    if not b or b["up"] + b["down"] < 1000:
        print("  东财不可用，改腾讯行情")
        b = breadth_tx(tx.universe())
    if b["up"] + b["down"] == 0:
        raise RuntimeError("快照为空")
    idx = indices()
    rows, src = sectors()
    now = time.localtime()
    hhmm = time.strftime("%H:%M", now)
    # 收盘后抓到的是收盘定格数据；午休抓到的是 11:30 定格数据，都要改标签，否则斜率会算错
    if hhmm > "15:00" or hhmm < "09:30":
        hhmm = "15:00"
    elif "11:31" < hhmm < "13:00":
        hhmm = "11:30"
    up, down = b["up"], b["down"]
    return {
        "t": hhmm,
        "up": up, "down": down, "flat": b["flat"],
        "amt": round(b["amt"] / 1e8, 1), "vol": round(b["vol"] / 1e8, 2),
        "trin": round((up / down) / (b["upAmt"] / b["downAmt"]), 3) if down and b["downAmt"] else None,
        "trinv": round((up / down) / (b["upVol"] / b["downVol"]), 3) if down and b["downVol"] else None,
        "limUp": b["limUp"], "limDown": b["limDown"],
        "flow": round(sum(r["f"] for r in rows), 1) if rows else None,
        "src": b["src"] + " / " + src,
        "top": rows[:5], "bot": rows[-5:][::-1],
        "idx": idx,
    }


def save(snap):
    day = time.strftime("%Y-%m-%d")
    if not os.path.isdir(SNAP_DIR):
        os.makedirs(SNAP_DIR)
    p = os.path.join(SNAP_DIR, day + ".json")
    data = {"date": day, "points": []}
    if os.path.exists(p):
        try:
            data = json.load(io.open(p, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    pts = [x for x in data.get("points", []) if x.get("t") != snap["t"]]
    pts.append(snap)
    pts.sort(key=lambda x: x["t"])
    data["points"] = pts
    io.open(p, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False))
    print("写入 %s 第 %d 个快照 %s" % (p, len(pts), snap["t"]))


def build_js():
    days = {}
    if os.path.isdir(SNAP_DIR):
        for fn in sorted(os.listdir(SNAP_DIR)):
            if not fn.endswith(".json"):
                continue
            try:
                d = json.load(io.open(os.path.join(SNAP_DIR, fn), encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if d.get("points"):
                days[d["date"]] = d["points"]
    dates = sorted(days)[-40:]
    payload = {
        "meta": {
            "generatedAt": time.strftime("%Y-%m-%d %H:%M"),
            "asOf": dates[-1] if dates else None,
            "yesterdayAmt": yesterday_amt(),
            "note": "量能比 = 当前累计成交额 ÷ 昨日全天成交额；括号里是「按 A 股日内成交分布，"
                    "这个时点通常已经完成多少」。",
        },
        "dates": dates,
        "days": {d: days[d] for d in dates},
    }
    body = "window.MIDDAY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";"
    tmp = OUT + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(body)
    os.replace(tmp, OUT)
    print("saved %s  %d 天" % (OUT, len(dates)))


def publish():
    """把 data/ 的改动提交并推送；没有改动就跳过。失败只打印，不中断。"""
    if "--no-git" in sys.argv:
        return False
    import subprocess

    def sh(*args):
        return subprocess.run(["git"] + list(args), cwd=ROOT,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    st = sh("status", "--porcelain", "data")
    if not st.stdout.strip():
        return False
    sh("add", "data")
    msg = "data: 盘中快照 %s（本机定时任务）" % time.strftime("%Y-%m-%d %H:%M")
    c = sh("commit", "-m", msg)
    if c.returncode != 0:
        print("    提交失败：" + c.stdout.decode("utf-8", "replace").strip()[:160])
        return False
    sh("pull", "--rebase", "--autostash", "origin", "main")
    for i in range(3):
        pr = sh("push", "origin", "main")
        if pr.returncode == 0:
            print("    已推送")
            return True
        print("    push 失败，8 秒后重试 %d/3" % (i + 1))
        time.sleep(8)
    print("    推送失败：" + pr.stdout.decode("utf-8", "replace").strip()[:160])
    return False


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    if "--light" in sys.argv:
        pt, day = now_point()
        if not day:
            print("分时接口没取到数据")
            return
        hhmm = time.localtime().tm_hour * 100 + time.localtime().tm_min
        age = breadth_age(day)
        need = (not has_breadth(day)) or (age is not None and age >= 60)
        if (1030 <= hhmm <= 1500) and need:
            print("  家数快照缺/偏旧（%s 分钟），补抓一次" % ("-" if age is None else age))
            try:
                snap = snapshot()
                save(snap)
                print("  上证 %s  涨%d 跌%d  成交 %.0f 亿" % (
                    (snap["idx"].get("上证") or {}).get("pct"), snap["up"], snap["down"], snap["amt"]))
            except Exception as e:  # noqa: BLE001
                print("  补抓失败：%s" % e)
        made, _ = backfill_minutes(day)[1:]
        cover = made[-1]["t"].replace(":", "") if made else ""
        extra = made + ([pt] if pt else [])
        n = merge_points(day, extra, cover)
        print("轻量刷新 %s：%d 点（当前 %s）" % (day, n, pt["t"] if pt else "-"))
        build_js()
        publish()
        return
    if "--from-minute" in sys.argv:
        day, made, cover = backfill_minutes()
        if not day:
            print("分时接口没取到数据")
            return
        n = merge_points(day, made, cover)
        print("分时回填 %s：补 %d 个时点，共 %d 点" % (day, len(made), n))
        build_js()
        return
    if "--rebuild" not in sys.argv:
        t = time.localtime()
        hhmm = t.tm_hour * 100 + t.tm_min
        lunch = 1131 < hhmm < 1300
        closed = hhmm < 930 or hhmm > 1500
        if (closed and not lunch) and "--force" not in sys.argv and hhmm < 1505:
            print("现在不是交易时段（%s），只重建页面数据" % time.strftime("%H:%M"))
            build_js()
            return
        snap = snapshot()
        if lunch:
            # 午休时行情定格在 11:30，补跑也按 11:30 记，不能记成 12:2x
            snap["t"] = "11:30"
        save(snap)
        print("上证 %s  涨%d 跌%d  成交 %.0f 亿  量TRIN %s  主力净流入 %s 亿  [%s]" % (
            (snap["idx"].get("上证") or {}).get("pct"), snap["up"], snap["down"],
            snap["amt"], snap["trinv"], snap["flow"], snap["src"]))
        # 无论抓到哪个点，都用分时把当天缺的时点补齐（电脑没开的时候尤其有用）
        try:
            h = jload(HISTORY)
            day = h["days"][-1]["date"]
            day2, made, cover = backfill_minutes(day)
            day = day2 or day
            if made:
                merge_points(day, made, cover)
                print("  分时回填 %d 个时点" % len(made))
        except Exception as e:  # noqa: BLE001
            print("  分时回填失败：%s" % e)
    build_js()
    if "--rebuild" not in sys.argv:
        publish()


if __name__ == "__main__":
    main()
