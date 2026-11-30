# -*- coding: utf-8 -*-
"""板块资金流：抓取东财行业板块的历史主力净流入 / 净占比 / 板块指数，输出 data/sectors.js。

指标口径：
  板块净占比 = 板块主力净流入 / 板块成交额（东财口径，%）
  大盘净占比 = (沪市 + 深市主力净流入) / (沪市 + 深市成交额)（%）
  相对强度 R = 板块净占比 - 大盘净占比（百分点）
R 上穿 0 轴 = 板块资金相对大盘转强（即使大盘在流出，板块仍在流入就能上穿）；下穿则转弱。

只用标准库，Python 3.8+。数据来源：东方财富公开行情（仅供个人研究）。
"""
import argparse
import gzip
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = core.ROOT
CACHE_DIR = os.path.join(ROOT, "data", "seccache")

SECTOR_LIST = ("https://push2.eastmoney.com/api/qt/clist/get?pn={pn}&pz=100&po=1&np=1"
               "&fltt=2&invt=2&fid=f62&fs=m:90+t:{kind}&fields=f12,f14,f62")

FFLOW = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
         "?lmt={lmt}&klt=101&secid={secid}&fields1=f1,f2,f3,f7"
         "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65")

KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
         "&klt=101&fqt=0&end=20500101&lmt={lmt}"
         "&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f53,f57")

INDEXES = [("1.000001", "沪市"), ("0.399106", "深市")]


KINDS = [(2, "ind"), (3, "con")]  # 2=行业板块, 3=概念板块

# 这些"概念板块"其实是全市场统计口径（两融、指数成分、基金仓位），不是题材，
# 留在列表里会一直霸榜，剔除掉更好用。
SKIP_CON = {
    "融资融券", "沪股通", "深股通", "MSCI中国", "富时罗素", "标准普尔", "富时A50",
    "HS300_", "深成500", "上证50_", "上证180_", "上证380", "中证500", "中证100",
    "深证100R", "创业板综", "创业板50", "央视50",
    "大盘股", "中盘股", "小盘股", "微盘股", "低价股", "百元股", "破净股",
    "大盘成长", "大盘价值", "中盘成长", "中盘价值", "小盘成长", "小盘价值",
    "科技风格", "2026中报预增", "2026中报预减", "预盈预增", "预亏预减",
    "基金减仓", "基金重仓", "社保重仓", "QFII重仓", "券商重仓",
}


def fetch_sector_list(log=print):
    """分页拉取行业 + 概念板块，接口 pz 上限 100。"""
    out = []
    seen = set()
    for kind, tag in KINDS:
        pn = 1
        n0 = len(out)
        while True:
            d = json.loads(core._get(SECTOR_LIST.format(pn=pn, kind=kind)))
            data = d.get("data") or {}
            diff = data.get("diff") or []
            for it in diff:
                code = it.get("f12")
                nm = it.get("f14") or ""
                if tag == "con" and nm in SKIP_CON:
                    continue
                if code and code not in seen:
                    seen.add(code)
                    out.append((code, nm, tag))
            total = data.get("total") or 0
            if not diff or pn * 100 >= total:
                break
            pn += 1
            time.sleep(0.05)
        log("  %s板块: %d 个" % ("行业" if tag == "ind" else "概念", len(out) - n0))
    log("板块列表合计: %d 个" % len(out))
    return out


def parse_flow(code, lmt):
    d = json.loads(core._get(FFLOW.format(lmt=lmt, secid="90." + code)))
    data = d.get("data") or {}
    rows = []
    for line in data.get("klines") or []:
        p = line.split(",")
        if len(p) < 13:
            continue
        try:
            rows.append([p[0], float(p[1]), float(p[6]), float(p[11])])
        except ValueError:
            continue
    return data.get("name") or "", rows


def cached_flow(code, lmt, log=print, refresh=False):
    path = os.path.join(CACHE_DIR, "%s.v1.json.gz" % code)
    if not refresh and os.path.exists(path):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                obj = json.load(f)
            if obj.get("lmt") == lmt and obj.get("rows"):
                return obj.get("name") or "", obj["rows"]
        except Exception:  # noqa: BLE001
            pass
    name, rows = parse_flow(code, lmt)
    if rows:
        try:
            if not os.path.isdir(CACHE_DIR):
                os.makedirs(CACHE_DIR)
            tmp = path + ".tmp"
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                json.dump({"name": name, "lmt": lmt, "rows": rows}, f)
            os.replace(tmp, path)
        except Exception:  # noqa: BLE001
            pass
    return name, rows


def index_series(secid, lmt):
    """指数日线：返回 {date: (close, amount)}"""
    d = json.loads(core._get(KLINE.format(secid=secid, lmt=lmt)))
    out = {}
    for line in (d.get("data") or {}).get("klines") or []:
        p = line.split(",")
        if len(p) < 3:
            continue
        try:
            out[p[0]] = (float(p[1]), float(p[2]))
        except ValueError:
            continue
    return out


def index_flow(secid, lmt):
    d = json.loads(core._get(FFLOW.format(lmt=lmt, secid=secid)))
    out = {}
    for line in (d.get("data") or {}).get("klines") or []:
        p = line.split(",")
        if len(p) < 7:
            continue
        try:
            out[p[0]] = float(p[1])
        except ValueError:
            continue
    return out


def build(days=90, workers=10, refresh=False, log=print):
    t0 = time.time()
    sectors = fetch_sector_list(log)
    lmt = max(days * 2, 120)

    # 大盘：沪市 + 深市
    k_price = {}
    k_amt = {}
    k_flow = {}
    for secid, _tag in INDEXES:
        for date, (close, amt) in index_series(secid, lmt).items():
            k_price.setdefault(date, close)
            k_amt[date] = k_amt.get(date, 0.0) + amt
        for date, flow in index_flow(secid, lmt).items():
            k_flow[date] = k_flow.get(date, 0.0) + flow

    dates = sorted(set(k_price) & set(k_amt) & set(k_flow))[-days:]
    if not dates:
        raise RuntimeError("大盘数据为空")

    mkt_ratio = []
    mkt_flow = []
    mkt_close = []
    for d in dates:
        amt = k_amt[d] or 1.0
        mkt_flow.append(round(k_flow[d] / 1e8, 2))
        mkt_ratio.append(round(100.0 * k_flow[d] / amt, 3))
        mkt_close.append(round(k_price[d], 2))
    log("大盘: %d 个交易日 %s -> %s" % (len(dates), dates[0], dates[-1]))

    def work(item):
        code, name, kind = item
        try:
            n, rows = cached_flow(code, lmt, log, refresh=refresh)
        except Exception as e:  # noqa: BLE001
            return None
        if not rows:
            return None
        by_date = {r[0]: r for r in rows}
        cl, fl, rt = [], [], []
        for d in dates:
            r = by_date.get(d)
            if r is None:
                cl.append(None)
                fl.append(None)
                rt.append(None)
            else:
                cl.append(round(r[3], 2))
                fl.append(round(r[1] / 1e8, 2))
                rt.append(round(r[2], 2))
        if sum(x is not None for x in rt) < max(20, len(dates) // 3):
            return None
        return {"c": code, "n": n or name, "k": kind, "cl": cl, "f": fl, "r": rt}

    out = []
    done = 0
    failed = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, it) for it in sectors]
        for f in as_completed(futs):
            done += 1
            r = f.result()
            if not r:
                failed += 1
            else:
                out.append(r)
            if done % 100 == 0 or done == len(sectors):
                log("  进度 %d/%d 成功%d 失败%d 用时%.0fs"
                    % (done, len(sectors), len(out), failed, time.time() - t0))

    # 相对强度 R = 板块净占比 - 大盘净占比
    for s in out:
        s["d"] = [None if (a is None or b is None) else round(a - b, 2)
                  for a, b in zip(s["r"], mkt_ratio)]
        s["last"] = s["f"][-1] if s["f"] else None

    out.sort(key=lambda x: (x.get("last") is None, -(x.get("last") or 0)))
    n_ind = sum(1 for s in out if s.get("k") == "ind")
    payload = {
        "meta": {
            "asOf": dates[-1],
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "days": len(dates),
            "source": "东方财富公开行情",
            "universe": "东财行业板块 + 概念板块（ind=%d, con=%d）" % (n_ind, len(out) - n_ind),
            "note": "净占比 = 主力净流入 / 成交额；R = 板块净占比 - 大盘净占比",
        },
        "dates": dates,
        "mkt": {"c": mkt_close, "f": mkt_flow, "r": mkt_ratio},
        # R 由前端用 板块净占比 − 大盘净占比 现算，不在文件里重复存一份
        "list": [{k: v for k, v in s.items() if k != "d"} for s in out],
    }
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "sectors.js"))
    args = ap.parse_args()

    payload = build(days=args.days, workers=args.workers, refresh=args.refresh)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    slim = {"meta": payload["meta"], "dates": payload["dates"], "mkt": payload["mkt"],
            "list": [{k: v for k, v in s.items() if k != "d"} for s in payload["list"]]}
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("window.SECTOR_DATA=")
        json.dump(slim, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    size = os.path.getsize(args.out) / 1024.0

    # 轻量索引：手机先拿它秒开板块列表（与 sectors_daily.py 保持一致）
    idx_path = os.path.join(os.path.dirname(args.out), "sectors_index.js")
    idx = {
        "meta": payload["meta"], "dates": payload["dates"], "mkt": payload["mkt"],
        "list": [{
            "c": s["c"], "n": s["n"], "k": s.get("k", "ind"),
            "cl": s["cl"][-1], "cl2": s["cl"][-2] if len(s["cl"]) > 1 else None,
            "f": s["f"][-1], "r": s["r"][-1], "d": s["d"][-1],
            "f5": round(sum(x for x in s["f"][-5:] if x is not None), 2),
        } for s in payload["list"]],
    }
    with open(idx_path, "w", encoding="utf-8") as f:
        f.write("window.SECTOR_INDEX=")
        json.dump(idx, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    print("已输出 %d 个板块 x %d 天 -> %s (%.0f KB)，索引 %.0f KB"
          % (len(slim["list"]), len(slim["dates"]), args.out, size,
             os.path.getsize(idx_path) / 1024.0))


if __name__ == "__main__":
    main()
