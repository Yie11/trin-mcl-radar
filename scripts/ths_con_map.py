# -*- coding: utf-8 -*-
"""概念板块 cid(30xxxx) → 同花顺概念指数代码(885xxx) 映射。

概念详情页里只出现一次 885xxx，就是它的概念指数代码。
结果缓存到 data/ths_con_idx.json，只补新板块。
"""
import json
import os
import re
import sys
import threading
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEC = os.path.join(ROOT, "data", "ths_sectors.js")
OUT = os.path.join(ROOT, "data", "ths_con_idx.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
LOCK = threading.Lock()


def load_map():
    if os.path.exists(OUT):
        try:
            return json.load(open(OUT, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def fetch_code(cid):
    url = "https://q.10jqka.com.cn/gn/detail/code/%s/" % cid
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Referer": "https://q.10jqka.com.cn/gn/"})
    with urllib.request.urlopen(req, timeout=15) as r:
        html = r.read().decode("gbk", "replace")
    found = re.findall(r"885\d{3}", html)
    return found[0] if found else None


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    s = open(SEC, encoding="utf-8").read()
    data = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    cons = [it for it in data["list"] if it.get("k") == "概念" and it.get("c")]
    print("概念板块 %d 个" % len(cons))
    m = load_map()
    todo = [it for it in cons if it["c"] not in m]
    print("需要补 %d 个" % len(todo))

    def work(it):
        for attempt in range(2):
            try:
                code = fetch_code(it["c"])
                if code:
                    with LOCK:
                        m[it["c"]] = {"n": it["n"], "code": code}
                    return
            except Exception:  # noqa: BLE001
                time.sleep(0.5 * (attempt + 1))
        with LOCK:
            m.setdefault(it["c"], {"n": it["n"], "code": None})

    threads = []
    for i, it in enumerate(todo):
        t = threading.Thread(target=work, args=(it,))
        t.start()
        threads.append(t)
        time.sleep(0.12)
        if i % 6 == 5:
            for t in threads:
                t.join()
            threads = []
    for t in threads:
        t.join()

    ok = sum(1 for v in m.values() if v.get("code"))
    json.dump(m, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("映射完成：%d 个有指数代码（共 %d）" % (ok, len(m)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
