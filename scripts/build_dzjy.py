# -*- coding: utf-8 -*-
"""大宗交易：东方财富 datacenter 每日明细（盘后 15~17 点出当天数据）。

说明
- 数据表 RPT_DATA_BLOCKTRADE，一行 = 一笔大宗成交（含买卖双方营业部）；
- 只取 A 股（SECURITY_TYPE=EQA），基金/REIT/债券不参与个股榜单；
- 按代码汇总：总成交额、笔数、成交额加权折价率、机构专用买入/卖出/净买；
- 输出 data/dzjy.js（window.DZJY）与 data/dzjy/<日期>.json 留底；
- 每只票带 dl（每笔明细），页面点开一行能看到买卖营业部。

用法：
    python scripts/build_dzjy.py                 # 当天，没有数据就往前找最近一个有数据的交易日
    python scripts/build_dzjy.py 2026-12-17      # 指定日期
"""
import io
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import core  # noqa: E402

DATA = os.path.join(ROOT, "data")
DZ_DIR = os.path.join(DATA, "dzjy")
OUT = os.path.join(DATA, "dzjy.js")

URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_DATA_BLOCKTRADE"
       "&columns=ALL&filter=(TRADE_DATE%3D%27{date}%27)&pageNumber={pn}&pageSize=500"
       "&sortColumns=DEAL_AMT&sortTypes=-1&source=WEB&client=WEB")

ORG = "机构专用"


def fetch(date):
    rows = []
    pn = 1
    while True:
        j = json.loads(core._get(URL.format(date=date, pn=pn), timeout=25))
        r = j.get("result") or {}
        data = r.get("data") or []
        rows += data
        pages = r.get("pages") or 1
        if pn >= pages or not data:
            break
        pn += 1
    return rows


def _num(v, scale=1.0):
    try:
        return round(float(v) / scale, 4)
    except (TypeError, ValueError):
        return None


def _short_seat(name):
    """营业部名字太长：保留券商 + 末尾营业部，去掉中间的冗余。"""
    t = (name or "").strip()
    t = t.replace("证券股份有限公司", "证券").replace("股份有限公司", "").replace("有限责任公司", "")
    t = t.replace("证券营业部", "").replace("营业部", "")
    return t[:22]


def aggregate(rows):
    by = {}
    for r in rows:
        if (r.get("SECURITY_TYPE") or "") != "EQA":
            continue
        c = str(r.get("SECURITY_CODE") or "")
        if not c:
            continue
        amt = float(r.get("DEAL_AMT") or 0)
        prem = float(r.get("PREMIUM_RATIO") or 0)
        buyer = (r.get("BUYER_NAME") or "").strip()
        seller = (r.get("SELLER_NAME") or "").strip()
        cur = by.get(c)
        if cur is None:
            cur = {
                "c": c, "n": r.get("SECURITY_NAME_ABBR"),
                "pct": _num(r.get("CHANGE_RATE")), "close": _num(r.get("CLOSE_PRICE")),
                "hs": _num(r.get("TURNOVER_RATE")),
                "amt": 0.0, "deals": 0, "prem": 0.0,
                "buyOrg": 0.0, "sellOrg": 0.0,
                "dl": [],
            }
            by[c] = cur
        cur["amt"] += amt / 1e8
        cur["deals"] += 1
        cur["prem"] += prem * amt  # 加权用（单位：元·小数），最后除以总成交额（元）
        cur["amtY"] = cur.get("amtY", 0.0) + amt
        if ORG in buyer:
            cur["buyOrg"] += amt / 1e8
        if ORG in seller:
            cur["sellOrg"] += amt / 1e8
        cur["dl"].append({
            "p": _num(r.get("DEAL_PRICE"), 1.0),
            "pr": round(prem * 100, 2),
            "v": _num(r.get("DEAL_VOLUME"), 1e4),  # 万股
            "a": round(amt / 1e8, 3),               # 亿元
            "b": _short_seat(buyer),
            "s": _short_seat(seller),
        })

    out = []
    for x in by.values():
        total = x.pop("amtY", 0.0) or 1e-9
        x["prem"] = round(x["prem"] / total * 100, 2)
        x["amt"] = round(x["amt"], 3)
        x["buyOrg"] = round(x["buyOrg"], 3)
        x["sellOrg"] = round(x["sellOrg"], 3)
        x["netOrg"] = round(x["buyOrg"] - x["sellOrg"], 3)
        x["dl"].sort(key=lambda d: -d["a"])
        out.append(x)
    # 榜单排序：机构净买 从高到低；无机构参与的按成交额排
    out.sort(key=lambda x: (-(x["netOrg"] or 0), -(x["amt"] or 0)))
    return out


def main():
    date = None
    for a in sys.argv[1:]:
        if a[:2] == "--":
            continue
        date = a
    if date:
        dates = [date]
    else:
        dates = []
        d = time.strftime("%Y-%m-%d")
        for i in range(7):
            dates.append(d)
            t = time.strptime(d, "%Y-%m-%d")
            y = time.mktime(t) - 86400
            d = time.strftime("%Y-%m-%d", time.localtime(y))

    rows = []
    use_date = None
    for d in dates:
        try:
            rows = fetch(d)
        except Exception as e:  # noqa: BLE001
            print("  %s 抓取失败: %s" % (d, e))
            rows = []
        if rows:
            use_date = d
            break
        time.sleep(0.3)

    if not rows:
        print("大宗交易没有数据（可能还没发布，保留旧文件）")
        return 0

    lst = aggregate(rows)
    total_amt = round(sum(x["amt"] for x in lst), 2)
    payload = {
        "meta": {"date": use_date, "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "count": len(lst), "deals": sum(x["deals"] for x in lst),
                 "amt": total_amt, "source": "东方财富 大宗交易（A股）",
                 "note": "只统计 A 股；机构=买卖方为「机构专用」；折价率为成交额加权，负值为折价"},
        "list": lst,
    }
    os.makedirs(DZ_DIR, exist_ok=True)
    with io.open(os.path.join(DZ_DIR, use_date + ".json"), "w", encoding="utf-8") as f:
        json.dump({"date": use_date, "rows": rows}, f, ensure_ascii=False)
    with io.open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write("window.DZJY = " + json.dumps(payload, ensure_ascii=False) + ";\n")

    top = [x for x in lst if x["netOrg"] > 0][:3]
    bot = sorted(lst, key=lambda x: x["netOrg"])[:3]
    print("大宗交易 %s：%d 只 / %d 笔 / 合计 %.1f 亿" % (
        use_date, len(lst), payload["meta"]["deals"], total_amt))
    print("  机构净买前3：", ", ".join("%s %+.2f亿" % (x["n"], x["netOrg"]) for x in top))
    print("  机构净卖前3：", ", ".join("%s %+.2f亿" % (x["n"], x["netOrg"]) for x in bot))
    print("saved", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
