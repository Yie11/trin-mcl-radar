# -*- coding: utf-8 -*-
"""本地服务器：手机连同一个 Wi-Fi，用浏览器打开电脑局域网地址即可。

    python scripts/serve.py            # 默认 8080 端口
    python scripts/serve.py --port 9000

页面右上角的刷新按钮会调用 /api/refresh 抓一次当日快照并重算指标。
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PY = sys.executable
_lock = threading.Lock()


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:  # noqa: BLE001
        return "127.0.0.1"
    finally:
        s.close()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_POST(self):
        if self.path.rstrip("/") != "/api/refresh":
            self.send_error(404)
            return
        if not _lock.acquire(blocking=False):
            self._json({"ok": False, "msg": "正在更新中，请稍候"})
            return
        try:
            subprocess.run([PY, os.path.join(ROOT, "scripts", "daily_update.py")],
                           cwd=ROOT, check=True, timeout=180,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            with open(os.path.join(DATA, "history.json"), "r", encoding="utf-8") as f:
                payload = json.load(f)
            last = payload["days"][-1]
            self._json({"ok": True, "date": last["date"], "up": last["up"], "down": last["down"],
                        "trin": last["trin"], "mcl": last["mcl"]})
        except Exception as e:  # noqa: BLE001
            self._json({"ok": False, "msg": str(e)[:200]})
        finally:
            _lock.release()

    def _json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()

    srv = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    ip = lan_ip()
    print("=" * 52)
    print("  A股宽度雷达 已启动")
    print("  电脑访问: http://127.0.0.1:%d" % args.port)
    print("  手机访问: http://%s:%d   (需同一 Wi-Fi)" % (ip, args.port))
    print("  Ctrl+C 停止")
    print("=" * 52)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
