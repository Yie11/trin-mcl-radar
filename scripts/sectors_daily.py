# -*- coding: utf-8 -*-
"""板块资金流：每日增量更新（只要 12 个请求，不像全量回补要 1000+ 次）。

思路：历史数据已经在 data/sectors.js 里，今天这一天的数据用「板块列表快照」一次拿全，
直接追加到末尾，不用再逐板块请求历史接口。

用法：
    python scripts/sectors_daily.py            # 抓当天快照，追加到 sectors.js
    python scripts/sectors_daily.py --dry-run  # 只打印要追加的内容，不写文件
    python scripts/sectors_daily.py --rebuild  # 用已有历史重算指标（不联网）

为什么这么改：每个板块一次历史请求 × 992 个板块，很容易被东财限流（15:35 那次就被封了）。
换成板块列表后，全市场一天的数据 11 个请求就够。
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

ROOT = core.ROOT
OUT = os.path.join(ROOT, "data", "sectors.js")
INDEX_OUT = os.path.join(ROOT, "data", "sectors_index.js")

KINDS = [(2, "ind"), (3, "con")]
SKIP_CON = {
    "融资融券", "沪股通", "深股通", "MSCI中国", "富时罗素", "标准普尔",
    "HS300_", "深成500", "上证50_", "中证500", "大盘股", "中盘股", "小盘股",
    "基金减仓", "基金重仓", "社保重仓", "QFII重仓", "券商重仓",
}

# 板块列表快照：f12代码 f14名称 f2最新价 f3涨跌幅 f62主力净流入(元) f184主力净占比(%)
LIST = ("https://push2.eastmoney.com/api/qt/clist/get?pn={pn}&pz=100&po=1&np=1"
        "&fltt=2&invt=2&fid=f62&fs=m:90+t:{kind}"
        "&fields=f2,f3,f12,f14,f62,f184")

# 大盘：上证 + 深证成指，一次拿两个指数的成交额与主力净流入
ULIST = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&invt=2"
         "&secids=1.000001,0.399106&fields=f2,f6,f12,f14,f62")


def load_page():
    if not os.path.exists(OUT):
        raise SystemExit("没有 data/sectors.js，先跑 scripts/build_sectors.py 做全量回补")
    s = open(OUT, encoding="utf-8").read()
    return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))


def fetch_boards(log=print):
    """返回 {code: {n, kind, close, pct, flow, ratio}}，flow 单位元。"""
    out = {}
    for kind, tag in KINDS:
        pn = 1
        while True:
            d = json.loads(core._get(LIST.format(pn=pn, kind=kind)))
            data = d.get("data") or {}
            diff = data.get("diff") or []
            for it in diff:
                code = it.get("f12")
                nm = it.get("f14") or ""
                if not code or (tag == "con" and nm in SKIP_CON):
                    continue
                out[code] = {
                    "n": nm, "kind": tag,
                    "close": it.get("f2"), "pct": it.get("f3"),
                    "flow": it.get("f62"), "ratio": it.get("f184"),
                }
            total = data.get("total") or 0
            if not diff or pn * 100 >= total:
                break
            pn += 1
            time.sleep(0.05)
        log("  %s板块快照 %d 个" % ("行业" if tag == "ind" else "概念", len(out)))
    return out


def fetch_market():
    """返回 (大盘主力净占比%, 上证收盘)。"""
    d = json.loads(core._get(ULIST))
    diff = (d.get("data") or {}).get("diff") or []
    amt = 0.0
    flow = 0.0
    sh_close = None
    for it in diff:
        a = it.get("f6")
        f = it.get("f62")
        if isinstance(a, (int, float)):
            amt += a
        if isinstance(f, (int, float)):
            flow += f
        if str(it.get("f12")) == "000001" and isinstance(it.get("f2"), (int, float)):
            sh_close = it["f2"]
    if not amt:
        return None, sh_close
    return round(100.0 * flow / amt, 3), sh_close


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rebuild", action="store_true", help="不联网，用已有数据重算")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:  # noqa: BLE001
        pass

    p = load_page()
    dates = list(p["dates"])
    last_date = dates[-1]
    today = time.strftime("%Y-%m-%d")
    # 文件里为了省体积不再存 R 数组，这里先按 净占比 − 大盘净占比 补出来，后面 fill() 直接用
    _mr = p["mkt"]["r"]
    for _s in p["list"]:
        if "d" not in _s:
            _s["d"] = [None if (v is None or _mr[i] is None) else round(v - _mr[i], 2)
                       for i, v in enumerate(_s["r"])]

    if not args.rebuild:
        boards = fetch_boards()
        mkt_ratio, sh_close = fetch_market()
        print("大盘主力净占比 %s%%，上证收盘 %s" % (mkt_ratio, sh_close))

        def fill(idx, s, b):
            """把板块 b 写进第 idx 个位置。"""
            if not b:
                if idx >= len(s["cl"]):
                    s["cl"].append(None); s["f"].append(None); s["r"].append(None); s["d"].append(None)
                return
            flow_yi = round(b["flow"] / 1e8, 2) if isinstance(b["flow"], (int, float)) else None
            ratio = b["ratio"] if isinstance(b["ratio"], (int, float)) else None
            close = b["close"] if isinstance(b["close"], (int, float)) else None
            diff = None if (ratio is None or mkt_ratio is None) else round(ratio - mkt_ratio, 2)
            if idx >= len(s["cl"]):
                s["cl"].append(close); s["f"].append(flow_yi); s["r"].append(ratio); s["d"].append(diff)
            else:
                s["cl"][idx] = close; s["f"][idx] = flow_yi
                s["r"][idx] = ratio; s["d"][idx] = diff

        # 交易日判断：同一天重跑 = 覆盖修正（顺便补上之前缺的上证收盘），不重复追加
        if today == last_date:
            print("今天的数据已经在里面了（%s），改为覆盖修正当天这一行" % today)
            idx = len(dates) - 1
            if sh_close is not None:
                p["mkt"]["c"][idx] = sh_close
            if mkt_ratio is not None:
                p["mkt"]["r"][idx] = mkt_ratio
            p["mkt"]["f"][idx] = round(sum(0 if b["flow"] is None else b["flow"] for b in boards.values()) / 1e8, 2)
            for s in p["list"]:
                fill(idx, s, boards.get(s["c"]))
            print("已修正 %s：%d 个板块" % (today, len(boards)))
        else:
            for s in p["list"]:
                fill(len(dates), s, boards.get(s["c"]))
            dates.append(today)
            p["dates"] = dates
            p["mkt"]["c"].append(sh_close)
            p["mkt"]["f"].append(round(sum(0 if b["flow"] is None else b["flow"] for b in boards.values()) / 1e8, 2))
            p["mkt"]["r"].append(mkt_ratio)
            print("已追加 %s：%d 个板块" % (today, len(boards)))

    # 只保留最近 60 天，控制文件体积
    keep = 60
    if len(dates) > keep:
        cut = len(dates) - keep
        p["dates"] = dates[cut:]
        for k in ("c", "f", "r"):
            p["mkt"][k] = p["mkt"][k][cut:]
        for s in p["list"]:
            for k in ("cl", "f", "r", "d"):
                s[k] = s[k][cut:]
    p["meta"]["asOf"] = p["dates"][-1]
    p["meta"]["generatedAt"] = time.strftime("%Y-%m-%d %H:%M:%S")
    p["meta"]["mode"] = "daily-snapshot"

    # 按当日净流入排序
    p["list"].sort(key=lambda x: (x.get("f") is None or x["f"][-1] is None, -(x["f"][-1] or 0)))

    if args.dry_run:
        print("dry-run：不写文件，最新日期 %s" % p["meta"]["asOf"])
        return
    tmp = OUT + ".tmp"
    # R = 板块净占比 − 大盘净占比，前端能算，不必存第三组数组（省约 1/3 体积）
    slim = {"meta": p["meta"], "dates": p["dates"], "mkt": p["mkt"],
            "list": [{k: v for k, v in s.items() if k != "d"} for s in p["list"]]}
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("window.SECTOR_DATA=")
        json.dump(slim, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    os.replace(tmp, OUT)
    print("已写入 %s（%d 板块 × %d 天，%.0f KB）"
          % (OUT, len(slim["list"]), len(slim["dates"]), os.path.getsize(OUT) / 1024.0))

    # 轻量索引：只放列表/排序要用的「最后一天」数值，手机先拿它秒开列表，再后台加载完整序列
    idx = {
        "meta": p["meta"], "dates": p["dates"], "mkt": p["mkt"],
        "list": [{
            "c": s["c"], "n": s["n"], "k": s.get("k", "ind"),
            "cl": s["cl"][-1], "cl2": s["cl"][-2] if len(s["cl"]) > 1 else None,
            "f": s["f"][-1], "r": s["r"][-1], "d": s["d"][-1],
            "f5": round(sum(x for x in s["f"][-5:] if x is not None), 2),
        } for s in p["list"]],
    }
    tmp2 = INDEX_OUT + ".tmp"
    with open(tmp2, "w", encoding="utf-8") as f:
        f.write("window.SECTOR_INDEX=")
        json.dump(idx, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    os.replace(tmp2, INDEX_OUT)
    print("已写入索引 %s（%.0f KB）" % (INDEX_OUT, os.path.getsize(INDEX_OUT) / 1024.0))


if __name__ == "__main__":
    main()
