# -*- coding: utf-8 -*-
"""数据源偏好的小开关。

东财 push2 经常按 IP 限流（一断就是几小时到几天）。在封锁期里，
让「腾讯 / 新浪 / 同花顺 / 上交所 / 中金所」这些源顶上，东财只当补充。

配置写在项目根目录 config.json：
    {"prefer_fallback": true, "until": "2026-12-16"}

过了 until 自动失效（回到东财优先），不用记得到时候改回来。
"""
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "config.json")


def config():
    if not os.path.exists(CFG):
        return {}
    try:
        with open(CFG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def fallback_first():
    """True = 先用腾讯/新浪等非东财源。"""
    c = config()
    if not c.get("prefer_fallback"):
        return False
    until = (c.get("until") or "").strip()
    if until:
        today = time.strftime("%Y-%m-%d")
        if today > until:
            return False
    return True


if __name__ == "__main__":
    print("prefer_fallback(now) =", fallback_first(), "| config =", config())
