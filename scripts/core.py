# -*- coding: utf-8 -*-
"""A股市场宽度核心模块：抓取 -> 汇总 -> 指标计算 -> 输出前端数据。

只用 Python 标准库，Python 3.8+ 即可运行。
数据来源：东方财富公开行情接口（仅供参考，不构成投资建议）。
"""
import csv
import gzip
import http.client
import json
import os
import random
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

FS = "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048"

CLIST = ("https://push2.eastmoney.com/api/qt/clist/get?pn={pn}&pz=100&po=1&np=1"
         "&fltt=2&invt=2&fid=f3&fs=" + FS +
         "&fields=f2,f3,f5,f6,f12,f13,f14")

KLINE = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={secid}"
         "&fields1=f1,f2,f3,f4,f5,f6"
         "&fields2=f51,f57,f59"
         "&klt=101&fqt=0&end=20500101&lmt={lmt}")

REFERER = "https://quote.eastmoney.com/"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


_tls = threading.local()

# 全局串行限流：东财对"短时间内大量请求"会做 IP 级连接拦截（RemoteDisconnected），
# 表现为成片失联、且没有明确的解封时间。默认 1 秒一个请求 + 随机抖动，
# 可用环境变量 EM_MIN_INTERVAL 调整（设 0 关闭）。
MIN_INTERVAL = float(os.environ.get("EM_MIN_INTERVAL", "1.0"))
_throttle_lock = threading.Lock()
_last_req = [0.0]


def _throttle():
    if MIN_INTERVAL <= 0:
        return
    with _throttle_lock:
        wait = _last_req[0] + MIN_INTERVAL - time.time()
        if wait > 0:
            time.sleep(wait + random.uniform(0, 0.25))
        _last_req[0] = time.time()


def _store():
    s = getattr(_tls, "conns", None)
    if s is None:
        s = _tls.conns = {}
    return s


def _drop(key):
    c = _store().pop(key, None)
    if c is not None:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass


def _get(url, referer=REFERER, timeout=20, retries=5):
    """带 keep-alive 的 GET：复用连接，避免每次请求都做 DNS + TLS 握手。"""
    u = urllib.parse.urlsplit(url)
    host = u.netloc
    path = u.path + ("?" + u.query if u.query else "")
    key = (host, u.scheme)
    headers = {
        "User-Agent": UA,
        "Referer": referer,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Accept-Encoding": "identity",
        "Connection": "keep-alive",
        "Host": host,
    }
    last = None
    for i in range(retries):
        _throttle()
        conn = _store().get(key)
        try:
            if conn is None:
                cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
                src = os.environ.get("EM_SOURCE_IP", "").strip()
                if src:
                    # 指定出口网卡（例如被东财封了宽带 IP 时，绑手机热点的地址）
                    conn = cls(host, timeout=timeout, source_address=(src, 0))
                else:
                    conn = cls(host, timeout=timeout)
                _store()[key] = conn
            conn.request("GET", path, headers=headers)
            r = conn.getresponse()
            body = r.read()
            if r.status != 200:
                raise RuntimeError("HTTP %d" % r.status)
            return body
        except Exception as e:  # noqa: BLE001
            last = e
            _drop(key)
            if i < retries - 1:
                time.sleep(0.35 * (i + 1) + random.random() * 0.25)
    raise RuntimeError("request failed: %s (%s)" % (url[:80], last))



def _pages():
    pn = 1
    total = None
    while True:
        d = json.loads(_get(CLIST.format(pn=pn)))
        data = d.get("data") or {}
        diff = data.get("diff") or []
        if total is None:
            total = data.get("total") or 0
        yield diff
        if not diff or pn * 100 >= total:
            break
        pn += 1
        time.sleep(0.05)


def fetch_stock_list(log=print):
    """返回 [(code, market, name), ...]，沪深京 A 股。"""
    out = {}
    for diff in _pages():
        for it in diff:
            code = it.get("f12")
            if code:
                out[(code, int(it.get("f13") or 0))] = it.get("f14") or ""
    res = [(c, m, n) for (c, m), n in out.items()]
    log("股票列表: %d 只" % len(res))
    return res


def snapshot_today(log=print):
    """用实时列表快照汇总“当日”宽度，返回 (date, dict)。"""
    up = down = flat = 0
    up_amt = down_amt = 0.0
    lim_up = lim_down = 0
    date = None
    for diff in _pages():
        for it in diff:
            pct = it.get("f3")
            amt = it.get("f6")
            code = it.get("f12") or ""
            name = it.get("f14") or ""
            if pct is None or not isinstance(pct, (int, float)):
                continue
            amt = amt if isinstance(amt, (int, float)) else 0.0
            if pct > 0:
                up += 1
                up_amt += amt
            elif pct < 0:
                down += 1
                down_amt += amt
            else:
                flat += 1
            thr = limit_threshold(code, name)
            if pct >= thr - 0.25:
                lim_up += 1
            elif pct <= -(thr - 0.25):
                lim_down += 1
    if up + down == 0:
        raise RuntimeError("快照为空，可能接口异常")
    # 用上证指数的最后一根K线确定交易日
    try:
        d = json.loads(_get(KLINE.format(secid="1.000001", lmt=1)))
        date = d["data"]["klines"][-1].split(",")[0]
    except Exception:  # noqa: BLE001
        date = time.strftime("%Y-%m-%d")
    row = {"up": up, "down": down, "flat": flat,
           "upAmt": up_amt, "downAmt": down_amt,
           "limitUp": lim_up, "limitDown": lim_down}
    log("快照 %s: 涨%d 跌%d 平%d 涨停%d 跌停%d" % (date, up, down, flat, lim_up, lim_down))
    return date, row


def fetch_kline(code, market, days=300):
    """返回该股票的日K列表 [(日期, 涨跌幅%, 成交额, 0, 0, 0)]（只取需要的三个字段，省流量）。"""
    d = json.loads(_get(KLINE.format(secid="%d.%s" % (market, code), lmt=days)))
    data = d.get("data")
    if not data or not data.get("klines"):
        return []
    rows = []
    for line in data["klines"]:
        p = line.split(",")
        if len(p) < 3:
            continue
        try:
            rows.append((p[0], float(p[2]), float(p[1]), 0.0, 0.0, 0.0))
        except ValueError:
            continue
    return rows


CACHE_DIR = os.path.join(ROOT, "data", "kcache")


def _cache_path(code, market, days):
    return os.path.join(CACHE_DIR, "%d.%s.%d.v2.gz" % (market, code, days))


def fetch_kline_cached(code, market, days):
    """带磁盘缓存的日K抓取，中断后可续跑。"""
    p = _cache_path(code, market, days)
    if os.path.exists(p):
        try:
            with gzip.open(p, "rt", encoding="utf-8") as f:
                return [tuple(r) for r in (json.loads(x) for x in f if x.strip())]
        except Exception:  # noqa: BLE001
            pass
    rows = fetch_kline(code, market, days)
    if rows:
        try:
            if not os.path.isdir(CACHE_DIR):
                os.makedirs(CACHE_DIR)
            tmp = p + ".tmp"
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
            os.replace(tmp, p)
        except Exception:  # noqa: BLE001
            pass
    return rows


def limit_threshold(code, name):
    n = (name or "").upper().replace(" ", "")
    if code.startswith(("688", "689", "300", "301")):
        return 20.0
    if code.startswith(("8", "4", "920")):
        return 30.0
    if "ST" in n:
        return 5.0
    return 10.0


def build_breadth(stocks, days=300, workers=16, log=print, use_cache=True):
    """抓全量日K -> 每日宽度字典 {date: {...}}。"""
    result = {}
    done = 0
    failed = 0
    t0 = time.time()
    total = len(stocks)

    def work(item):
        code, market, name = item
        try:
            rows = fetch_kline_cached(code, market, days) if use_cache else fetch_kline(code, market, days)
        except Exception:  # noqa: BLE001
            return None
        if not rows:
            return None
        return (name, limit_threshold(code, name), rows)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, it) for it in stocks]
        for f in as_completed(futs):
            done += 1
            r = f.result()
            if not r:
                failed += 1
                continue
            _, thr, rows = r
            for date, pct, amount, close, high, low in rows:
                d = result.get(date)
                if d is None:
                    d = result[date] = {"up": 0, "down": 0, "flat": 0,
                                        "upAmt": 0.0, "downAmt": 0.0,
                                        "limitUp": 0, "limitDown": 0}
                if pct > 0:
                    d["up"] += 1
                    d["upAmt"] += amount
                elif pct < 0:
                    d["down"] += 1
                    d["downAmt"] += amount
                else:
                    d["flat"] += 1
                if pct >= thr - 0.25:
                    d["limitUp"] += 1
                elif pct <= -(thr - 0.25):
                    d["limitDown"] += 1
            if done % 250 == 0 or done == total:
                log("  进度 %d/%d  成功%d 失败%d  用时%.0fs"
                    % (done, total, done - failed, failed, time.time() - t0))
    log("抓取完成 %d/%d，失败 %d，用时 %.0fs，覆盖 %d 个交易日"
        % (done - failed, total, failed, time.time() - t0, len(result)))
    return result


def ema(series, n):
    """指数移动平均，alpha = 2/(n+1)，与通达信/同花顺 EMA 一致。"""
    a = 2.0 / (n + 1)
    out = []
    prev = None
    for x in series:
        prev = x if prev is None else a * x + (1 - a) * prev
        out.append(prev)
    return out


def compute_indicators(days_rows, fast=19, slow=39, mma_n=10):
    """days_rows: 按日期升序的 [{date, up, down, flat, upAmt, downAmt, limitUp, limitDown}]"""
    adv = [r["up"] - r["down"] for r in days_rows]
    e_fast = ema(adv, fast)
    e_slow = ema(adv, slow)
    mcl = [f - s for f, s in zip(e_fast, e_slow)]
    mma = ema(mcl, mma_n)
    msi = []
    acc = 0.0
    for v in mcl:
        acc += v
        msi.append(acc)
    base = msi[-1] if msi else 0.0

    out = []
    for i, r in enumerate(days_rows):
        up, down = r["up"], r["down"]
        total = up + down
        red = (100.0 * up / total) if total else 0.0
        num_ratio = (up / down) if down else (999.0 if up else 1.0)
        amt_ratio = (r["upAmt"] / r["downAmt"]) if r["downAmt"] else (999.0 if r["upAmt"] else 1.0)
        trin = num_ratio / amt_ratio if amt_ratio else 0.0
        amt_share = (100.0 * r["upAmt"] / (r["upAmt"] + r["downAmt"])
                     if (r["upAmt"] + r["downAmt"]) else 50.0)
        out.append({
            "date": r["date"],
            "up": up,
            "down": down,
            "flat": r["flat"],
            "redRate": round(red, 2),
            "upAmt": round(r["upAmt"] / 1e8, 2),      # 亿元
            "downAmt": round(r["downAmt"] / 1e8, 2),
            "amtShare": round(amt_share, 2),
            "numRatio": round(min(num_ratio, 999.0), 2),
            "amtRatio": round(min(amt_ratio, 999.0), 2),
            "trin": round(trin, 3),
            "adv": adv[i],
            "ema19": round(e_fast[i], 2),
            "ema39": round(e_slow[i], 2),
            "mcl": round(mcl[i], 2),
            "mma": round(mma[i], 2),
            "msi": round(msi[i] - base, 2),           # 麦克连累计指数（以最后一天为0）
            "limitUp": r["limitUp"],
            "limitDown": r["limitDown"],
        })
    return out


def save_breadth(path, breadth):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["date", "up", "down", "flat", "upAmt", "downAmt", "limitUp", "limitDown"])
        for d in sorted(breadth):
            r = breadth[d]
            w.writerow([d, r["up"], r["down"], r["flat"],
                        "%.2f" % r["upAmt"], "%.2f" % r["downAmt"],
                        r["limitUp"], r["limitDown"]])


def load_breadth(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            try:
                out[row["date"]] = {
                    "up": int(row["up"]), "down": int(row["down"]), "flat": int(row["flat"]),
                    "upAmt": float(row["upAmt"]), "downAmt": float(row["downAmt"]),
                    "limitUp": int(row["limitUp"]), "limitDown": int(row["limitDown"]),
                }
            except (KeyError, ValueError):
                continue
    return out


def write_page(data_dir, breadth, meta=None, keep=180, fast=19, slow=39, log=print):
    """breadth -> indicators -> data/history.js + history.json"""
    rows = [dict(date=d, **breadth[d]) for d in sorted(breadth)]
    rows = [r for r in rows if (r["up"] + r["down"]) >= 100]
    rows = rows[-keep:]
    days = compute_indicators(rows, fast=fast, slow=slow)
    payload = {
        "meta": dict({
            "title": "A股宽度雷达",
            "generatedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
            "universe": "沪深京A股（含ST，剔除停牌）",
            "days": len(days),
            "params": {"fast": fast, "slow": slow},
            "source": "东方财富公开行情",
        }, **(meta or {})),
        "days": days,
    }
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, "history.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(data_dir, "history.js"), "w", encoding="utf-8") as f:
        f.write("window.RADAR_DATA=")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";")
    log("已输出 %d 天 -> data/history.js" % len(days))
    return payload
