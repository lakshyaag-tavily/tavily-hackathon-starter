"""Local web UI for the permit guide. Keeps the Tavily key server-side.

    uv run --env-file .env python permit_guide/server.py   ->  http://127.0.0.1:8765
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from guide import find_architects, find_contractors, quick_pages, research

PAGE_FILE = Path(__file__).parent / "index.html"  # read per request so design edits show on refresh


NAV = (b'<style>#xnav{position:fixed;top:0;left:0;right:0;height:88px;z-index:99999;background:#fff;border-bottom:1px solid #d9dee6;font-family:system-ui,sans-serif}'
       b'#xnav .x1{height:44px;display:flex;align-items:center;gap:10px;padding:0 14px;font-weight:700;font-size:17px;white-space:nowrap;overflow:hidden;color:#1c2330}'
       b'#xnav .x2{height:44px;display:flex;gap:2px;padding:0 8px;overflow-x:auto;font-weight:600;font-size:15px}'
       b'#xnav a{display:flex;align-items:center;padding:0 12px;color:#4a5568;text-decoration:none;border-bottom:3px solid transparent;white-space:nowrap}#xnav a.on{color:#1f5fa6;border-color:#1f5fa6}'
       b'body{padding-top:88px!important;box-sizing:border-box}#map{height:calc(100vh - 88px)!important}</style>'
       b'<div id="xnav"><div class="x1"><svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><polygon fill="#c8202f" points="12,1 14.75,7.24 21.53,6.5 17.5,12 21.53,17.5 14.75,16.76 12,23 9.25,16.76 2.47,17.5 6.5,12 2.47,6.5 9.25,7.24"/></svg>Chicago&#39;s Personal Building Permit Expeditor</div>'
       b'<nav class="x2" aria-label="Main"><a href="/">Home</a><a href="/map" class="MAP">Map</a><a href="/#app">My application</a><a href="/violations" class="VIO">Violations</a><a href="/leads" class="LEAD">For contractors</a></nav></div>')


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
            self._send(200, with_nav((Path(__file__).parent / "leads.html").read_bytes(), b"LEAD"), "text/html; charset=utf-8")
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
