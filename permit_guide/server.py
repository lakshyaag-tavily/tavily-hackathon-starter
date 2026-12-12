"""Local web UI for the permit guide. Keeps the Tavily key server-side.

    uv run --env-file .env python permit_guide/server.py   ->  http://127.0.0.1:8765
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from guide import find_architects, find_contractors, quick_pages, research

PAGE_FILE = Path(__file__).parent / "index.html"  # read per request so design edits show on refresh


NAV = (b'<style>#xnav{position:fixed;top:0;left:0;right:0;height:44px;z-index:99999;background:#fff;border-bottom:1px solid #d9dee6;display:flex;gap:4px;padding:0 12px;font:600 15px system-ui,sans-serif}'
       b'#xnav a{display:flex;align-items:center;padding:0 12px;color:#4a5568;text-decoration:none;border-bottom:3px solid transparent}#xnav a.on{color:#1f5fa6;border-color:#1f5fa6}'
       b'body{padding-top:44px!important;box-sizing:border-box}#map{height:calc(100vh - 44px)!important}</style>'
       b'<nav id="xnav" aria-label="Main"><a href="/">Home</a><a href="/map" class="MAP">Map</a><a href="/#app">My application</a><a href="/violations" class="VIO">Violations</a></nav>')


def with_nav(page: bytes, on: bytes, framed: bool = False) -> bytes:
    if framed:  # the homepage embeds /map in an iframe; it already has the ribbon
        return page
    return page.replace(b"<body>", b"<body>" + NAV.replace(on, b"on", 1), 1) if b"<body>" in page else page


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/quick":
            q = parse_qs(urlparse(self.path).query).get("goal", [""])[0][:300]
            self._send(200, json.dumps({"pages": quick_pages(q)}).encode(), "application/json")
        elif self.path == "/":
            self._send(200, PAGE_FILE.read_bytes(), "text/html; charset=utf-8")
        elif self.path.split("?")[0] == "/violations":
            self._send(200, with_nav((Path(__file__).parent / "violations.html").read_bytes(), b"VIO"), "text/html; charset=utf-8")
        elif self.path.split("?")[0] == "/leads":
            self._send(200, (Path(__file__).parent / "leads.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/map":  # built by map_311.py; read per request so a rebuild shows without a restart
            f = Path(__file__).parent / "311_map.html"
            if f.exists():
                self._send(200, with_nav(f.read_bytes(), b"MAP", self.headers.get("Sec-Fetch-Dest") == "iframe"), "text/html; charset=utf-8")
            else:
                self._send(404, b"Run permit_guide/map_311.py first", "text/plain")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path not in ("/api/guide", "/api/architects", "/api/contractors"):
            return self._send(404, b"not found", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if self.path == "/api/contractors":
                out = {"results": find_contractors(body.get("address", "").strip()[:100], body.get("goal", "").strip()[:200])}
                return self._send(200, json.dumps(out).encode(), "application/json")
            if self.path == "/api/architects":
                out = {"results": find_architects(body.get("address", "").strip()[:100], body.get("goal", "").strip()[:200])}
                return self._send(200, json.dumps(out).encode(), "application/json")
            goal = body["goal"].strip()[:500]
            if not goal:
                raise ValueError("goal required")
            ctx = "; ".join(f"{k}: {body[k].strip()[:200]}" for k in ("address", "role", "details") if body.get(k, "").strip())
            res = research(f"{goal} ({ctx})" if ctx else goal, "pro" if body.get("deep") else "mini")
            out = {"data": res["content"], "sources": res.get("sources", [])}
            self._send(200, json.dumps(out).encode(), "application/json")
        except Exception as e:  # report to the UI instead of a dropped connection
            self._send(500, json.dumps({"error": str(e)}).encode(), "application/json")


if __name__ == "__main__":
    print("Permit guide at http://127.0.0.1:8765")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
