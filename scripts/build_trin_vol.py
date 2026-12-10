# -*- coding: utf-8 -*-
"""量 TRIN（Arms Index 的成交量口径）

    量 TRIN = (上涨家数 / 下跌家数) / (上涨股成交量 / 下跌股成交量)

数据源：腾讯日线（东财被限流时可用），逐只股票取日线的成交量（手）。
输出 data/trin_vol.js：{ meta, dates, trinv[], up[], down[] }
    顺便把额 TRIN 也一起算出来，方便对比。

用法：
    python scripts/build_trin_vol.py                # 增量（有缓存）
    python scripts/build_trin_vol.py --limit 50     # 只跑前 50 只（冒烟）
    python scripts/build_trin_vol.py --workers 8    # 并发
    python scripts/build_trin_vol.py --no-cache     # 忽略缓存
"""
import gzip
import io
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(DATA, "vcache")
OUT = os.path.join(DATA, "trin_vol.js")
KCACHE = os.path.join(DATA, "kcache")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

TX = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq")

ARGS = sys.argv[1:]
DAYS = int(ARGS[ARGS.index("--days") + 1]) if "--days" in ARGS else 260
WORKERS = int(ARGS[ARGS.index("--workers") + 1]) if "--workers" in ARGS else 3
LIMIT = int(ARGS[ARGS.index("--limit") + 1]) if "--limit" in ARGS else 0
USE_CACHE = "--no-cache" not in ARGS


def get(url):
    """取一次；被限流时退避重试。"""
    last = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.8 * (i + 1))
    raise last


def tx_code(market, code):
    if code.startswith(("8", "4", "920")):
        pre = "bj"
    elif market == 1:
        pre = "sh"
    else:
        pre = "sz"
    return pre + code


SINA = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
        "CN_MarketData.getKLineData?symbol=%s&scale=240&ma=no&datalen=%d")


def fetch_sina(code_str, days):
    """新浪日线：一天一条，含成交量（股）。"""
    raw = get(SINA % (code_str, days))
    txt = raw.decode("utf-8", "ignore").strip()
    if not txt.startswith("["):
        return []
    rows = json.loads(txt)
    out = []
    prev = None
    for r in rows:
        try:
            close = float(r["close"])
            vol = float(r["volume"])
        except (KeyError, ValueError):
            continue
        pct = None if prev is None else (close / prev - 1.0) * 100.0
        prev = close
        out.append([str(r["day"])[:10], round(pct, 2) if pct is not None else None, vol])
    return out


def fetch(code_str, days):
    """先新浪，失败再退回腾讯。"""
    try:
        rows = fetch_sina(code_str, days)
        if rows:
            return rows
    except Exception:  # noqa: BLE001
        pass
    url = TX % (code_str, days)
    d = json.loads(get(url).decode("utf-8", "ignore"))
    node = (d.get("data") or {}).get(code_str) or {}
    rows = node.get("qfqday") or node.get("day") or []
    out = []
    prev = None
    for r in rows:
        try:
            close = float(r[2])
            vol = float(r[5])
        except (IndexError, ValueError):
            continue
        pct = None if prev is None else (close / prev - 1.0) * 100.0
        prev = close
        out.append([r[0], round(pct, 2) if pct is not None else None, vol])
    return out


def cache_path(code_str):
    return os.path.join(CACHE, code_str + ".json.gz")


def load_cache(code_str):
    p = cache_path(code_str)
    if not os.path.exists(p):
        return None
    try:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def save_cache(code_str, rows):
    if not os.path.isdir(CACHE):
        os.makedirs(CACHE)
    tmp = cache_path(code_str) + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(rows, f)
    os.replace(tmp, cache_path(code_str))


def stock_list():
    """从既有的 kcache 文件名里恢复股票池（market.code.days.v2.gz）。"""
    out = []
    if not os.path.isdir(KCACHE):
        return out
    for fn in os.listdir(KCACHE):
        if not fn.endswith(".v2.gz"):
            continue
        parts = fn.split(".")
        if len(parts) < 4:
            continue
        try:
            market = int(parts[0])
        except ValueError:
            continue
        out.append((market, parts[1]))
    out.sort()
    return out


def main():
    stocks = stock_list()
    if LIMIT:
        stocks = stocks[:LIMIT]
    print("股票池 %d 只，取 %d 天，并发 %d" % (len(stocks), DAYS, WORKERS))

    today = None
    try:
        hp = os.path.join(DATA, "history.json")
        if os.path.exists(hp):
            today = json.load(open(hp, encoding="utf-8"))["days"][-1]["date"]
    except Exception:  # noqa: BLE001
        today = None

    per_date = {}
    done = failed = 0
    t0 = time.time()
    lock_states = {"done": 0}

    def work(item):
        market, code = item
        cs = tx_code(market, code)
        rows = load_cache(cs) if USE_CACHE else None
        if rows and today and rows[-1][0] >= today:
            return rows
        # 缓存过期（或没有缓存）就重抓；抓失败才退回旧缓存
        try:
            fresh = fetch(cs, DAYS)
        except Exception:  # noqa: BLE001
            return rows
        if not fresh:
            return rows
        if USE_CACHE:
            try:
                save_cache(cs, fresh)
            except Exception:  # noqa: BLE001
                pass
        return fresh

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(work, s) for s in stocks]
        for f in as_completed(futs):
            done += 1
            try:
                rows = f.result()
            except Exception:  # noqa: BLE001
                rows = None
            if not rows:
                failed += 1
            else:
                for d, pct, vol in rows:
                    if pct is None:
                        continue
                    slot = per_date.setdefault(d, [0, 0, 0.0, 0.0])  # up, down, upVol, downVol
                    if pct > 0:
                        slot[0] += 1
                        slot[2] += vol
                    elif pct < 0:
                        slot[1] += 1
                        slot[3] += vol
            if done % 200 == 0:
                print("  %d/%d  失败 %d  %.0fs" % (done, len(stocks), failed, time.time() - t0))

    # 只保留够多样本的交易日（避免退市股的历史噪音）
    dates = sorted(d for d, v in per_date.items() if v[0] + v[1] >= 300)
    trinv, ups, downs = [], [], []
    for d in dates:
        up, dn, uv, dv = per_date[d]
        ups.append(up)
        downs.append(dn)
        trinv.append(round((up / dn) / (uv / dv), 3) if dn and dv and uv else None)

    payload = {
        "meta": {
            "asOf": dates[-1] if dates else None,
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "腾讯行情日线（成交量口径）",
            "note": "量 TRIN = (涨家数/跌家数)/(涨股成交量/跌股成交量)；额 TRIN 用成交额。",
            "days": len(dates),
            "stocks": len(stocks) - failed,
        },
        "dates": dates,
        "trinv": trinv,
        "up": ups,
        "down": downs,
    }
    body = "window.TRIN_VOL=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";"
    tmp = OUT + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(body)
    os.replace(tmp, OUT)
    print("saved %s  %d 天  %d 只  失败 %d  %.0fs" % (OUT, len(dates), len(stocks) - failed, failed, time.time() - t0))
    if dates:
        print("最新 %s  量TRIN %.3f  涨/%d 跌/%d" % (dates[-1], trinv[-1] or 0, ups[-1], downs[-1]))


if __name__ == "__main__":
    main()
