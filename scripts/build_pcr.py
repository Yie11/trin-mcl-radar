#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建期权 PCR 数据。

数据源：
  1) 上海证券交易所「股票期权 - 每日统计」（官方，含成交量与持仓量）
     POST https://query.sse.com.cn/commonQuery.do
     sqlId=COMMON_SSE_ZQPZ_YSP_QQ_SJTJ_MRTJ_CX  tradeDate=YYYYMMDD
  2) 东方财富 沪深300 日 K（用于叠加对比）
输出：data/pcr.js  ->  window.PCR_DATA
"""
import os
import json
import gzip
import http.client
import time
import datetime as dt
import urllib.request
import urllib.parse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(DATA, "pcr.js")
CACHE = os.path.join(DATA, "pcrcache")

SSE_URL = "https://query.sse.com.cn/commonQuery.do"
SQL_ID = "COMMON_SSE_ZQPZ_YSP_QQ_SJTJ_MRTJ_CX"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
EM_KLINE = "https://push2his.eastmoney.com/api/qt/stock/kline/get"

DAYS = 90


def _num(v):
    if v is None:
        return 0.0
    s = str(v).replace(",", "").strip()
    if not s or s in ("-", "--"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _open(url, timeout=20, method="GET", body=None, headers=None):
    """用 http.client 发请求，支持 EM_SOURCE_IP 指定出口网卡（热点兜底）。"""
    u = urllib.parse.urlsplit(url)
    src = os.environ.get("EM_SOURCE_IP", "").strip()
    cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    kw = {"source_address": (src, 0)} if src else {}
    c = cls(u.netloc, timeout=timeout, **kw)
    path = u.path + ("?" + u.query if u.query else "")
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        return r.read().decode("utf-8", "replace")
    finally:
        try:
            c.close()
        except Exception:  # noqa: BLE001
            pass


def http_post(url, body, headers, timeout=20, retries=2):
    last = None
    for i in range(retries + 1):
        try:
            return _open(url, timeout, "POST", body.encode("utf-8"), headers)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.6 + i)
    raise last


def http_get(url, headers, timeout=20, retries=2):
    last = None
    for i in range(retries + 1):
        try:
            return _open(url, timeout, "GET", None, headers)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.6 + i)
    raise last


def fetch_day(day):
    """返回该交易日上交所各标的的统计列表（无数据时返回 []）。"""
    body = urllib.parse.urlencode({
        "isPagination": "true",
        "sqlId": SQL_ID,
        "tradeDate": day.replace("-", ""),
        "pageHelp.pageSize": 25,
        "pageHelp.cacheSize": 1,
    })
    txt = http_post(SSE_URL, body, {
        "User-Agent": UA,
        "Referer": "https://www.sse.com.cn/",
        "Content-Type": "application/x-www-form-urlencoded",
    })
    obj = json.loads(txt)
    return (obj.get("pageHelp") or {}).get("data") or []


def fetch_hs300_tencent():
    """腾讯兜底：沪深300 日线收盘（东财被封时用）。"""
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh000300,day,,,%d,qfq"
           % (DAYS + 20))
    txt = http_get(url, {"User-Agent": UA, "Referer": "https://gu.qq.com/"})
    obj = json.loads(txt)
    node = ((obj.get("data") or {}).get("sh000300") or {})
    kl = node.get("qfqday") or node.get("day") or []
    out = []
    for row in kl:
        # ["2026-11-30","开盘","收盘","最高","最低","成交量"]
        if len(row) >= 3:
            try:
                out.append((row[0], float(row[2])))
            except ValueError:
                continue
    return out


def fetch_hs300():
    try:
        q = {
            "secid": "1.000300",
            "fields1": "f1,f2,f3,f4,f5,f6",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
            "klt": "101",
            "fqt": "1",
            "end": "20500101",
            "lmt": str(DAYS + 20),
        }
        url = EM_KLINE + "?" + urllib.parse.urlencode(q)
        txt = http_get(url, {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"})
        obj = json.loads(txt)
        kl = ((obj.get("data") or {}).get("klines")) or []
        out = []
        for row in kl:
            p = row.split(",")
            out.append((p[0], float(p[2])))
        if out:
            return out
    except Exception:  # noqa: BLE001
        pass
    return fetch_hs300_tencent()


def main():
    os.makedirs(CACHE, exist_ok=True)
    today = dt.date.today()
    days = []
    stats = {}
    d = today
    tries = 0
    while len(days) < DAYS and tries < DAYS * 3:
        tries += 1
        if d.weekday() < 5:
            key = d.strftime("%Y-%m-%d")
            cf = os.path.join(CACHE, key + ".json.gz")
            try:
                if os.path.exists(cf):
                    with gzip.open(cf, "rt", encoding="utf-8") as f:
                        rows = json.load(f)
                    if not rows:  # 空结果不能当缓存：当日未发布时抓过，发布后就永远补不上了
                        os.remove(cf)
                        rows = fetch_day(key)
                        if rows:
                            with gzip.open(cf, "wt", encoding="utf-8") as f:
                                json.dump(rows, f, ensure_ascii=False)
                        time.sleep(0.15)
                else:
                    rows = fetch_day(key)
                    if rows:
                        with gzip.open(cf, "wt", encoding="utf-8") as f:
                            json.dump(rows, f, ensure_ascii=False)
                    time.sleep(0.15)
                if rows:
                    days.append(key)
                    stats[key] = rows
            except Exception as e:  # noqa: BLE001
                print("skip %s: %s" % (key, e))
        d -= dt.timedelta(days=1)

    days.sort()
    if not days:
        raise SystemExit("没有取到任何交易日数据")

    underlyings = []
    seen = set()
    for key in days:
        for r in stats[key]:
            code = r.get("SECURITY_CODE")
            if code and code not in seen:
                seen.add(code)
                underlyings.append((code, r.get("SECURITY_ABBR") or code))
    underlyings.sort()

    def series(code, field):
        out = []
        for key in days:
            val = None
            for r in stats[key]:
                if r.get("SECURITY_CODE") == code:
                    val = _num(r.get(field))
                    break
            out.append(val if val is not None else 0.0)
        return out

    und = []
    for code, name in underlyings:
        und.append({
            "c": code,
            "n": name,
            "cv": series(code, "CALL_VOLUME"),
            "pv": series(code, "PUT_VOLUME"),
            "co": series(code, "LEAVES_CALL_QTY"),
            "po": series(code, "LEAVES_PUT_QTY"),
        })

    mkt = {
        "cv": [round(sum(u["cv"][i] for u in und), 0) for i in range(len(days))],
        "pv": [round(sum(u["pv"][i] for u in und), 0) for i in range(len(days))],
        "co": [round(sum(u["co"][i] for u in und), 0) for i in range(len(days))],
        "po": [round(sum(u["po"][i] for u in und), 0) for i in range(len(days))],
    }

    hs = fetch_hs300()
    hsmap = dict(hs)
    px = [hsmap.get(k) for k in days]
    # 缺失的用前值补齐
    last = None
    for i, v in enumerate(px):
        if v is None:
            px[i] = last
        else:
            last = v

    payload = {
        "meta": {
            "asOf": days[-1],
            "generatedAt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "days": len(days),
            "source": "上交所股票期权每日统计（沪市标的）",
            "note": "PCR = 认沽 ÷ 认购，直接按成交量/持仓量加总计算，不做品种平均",
        },
        "dates": days,
        "mkt": mkt,
        "und": und,
        "hs300": px,
    }

    js = "window.PCR_DATA=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(js)
    print("saved %s  %d bytes  %d days  %d underlyings  %s -> %s"
          % (OUT, len(js), len(days), len(und), days[0], days[-1]))
    for u in und:
        i = -1
        cv, pv = u["cv"][i], u["pv"][i]
        co, po = u["co"][i], u["po"][i]
        print("  %s %s  量PCR %.2f  仓PCR %.2f" % (u["c"], u["n"], pv / cv if cv else 0, po / co if co else 0))


if __name__ == "__main__":
    main()
