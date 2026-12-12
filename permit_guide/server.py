"""Local web UI for the permit guide. Keeps the Tavily key server-side.

    uv run --env-file .env python permit_guide/server.py   ->  http://127.0.0.1:8765
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from guide import find_architects, find_contractors, quick_pages, research

PORT = int(os.environ.get("PORT", 8765))
PAGE_FILE = Path(__file__).parent / "index.html"  # read per request so design edits show on refresh


NAV = (b'<style>.xhead{--muted:#475770;--line:#d3dbe6;--blue:#0b5fa5;--flag:#41b6e6;font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;background:#fff;z-index:99999}.xhead *{box-sizing:border-box}.xhead .flagbar{height:14px;background:linear-gradient(var(--flag) 0 4px,transparent 4px 10px,var(--flag) 10px 14px)}.xhead header{border-bottom:1px solid var(--line)}.xhead .t{max-width:760px;margin:0 auto;padding:10px 16px;display:flex;align-items:center;gap:10px;min-height:56px}.xhead .t svg{width:26px;height:26px;flex:none}.xhead .t strong{font-size:17px;line-height:1.2;letter-spacing:-.01em;color:#14213a}.xhead nav{max-width:760px;margin:0 auto;padding:0 16px;display:flex;flex-wrap:wrap;gap:0 4px}.xhead nav a{display:flex;align-items:center;min-height:44px;padding:0 10px;font-size:15px;font-weight:600;color:var(--muted);text-decoration:none;white-space:nowrap;border-bottom:3px solid transparent}.xhead nav{flex-wrap:nowrap}.xhead nav a{gap:6px}.xhead nav a svg{width:18px;height:18px;flex:none}.xhead nav .s{display:none}@media (max-width:560px){.xhead nav{padding:0 4px;gap:0}.xhead nav a{flex:1 1 0;flex-direction:column;justify-content:center;gap:2px;padding:6px 4px;font-size:11.5px;min-height:48px;text-align:center;white-space:normal}.xhead nav .l{display:none}.xhead nav .s{display:inline}}.xhead nav a[aria-current]{color:var(--blue);border-bottom-color:var(--blue)}#xnav{position:fixed;top:0;left:0;right:0}body{padding-top:var(--xh,114px)!important;box-sizing:border-box}#map{height:calc(100vh - var(--xh,114px))!important}</style>'
       b'<div class="xhead" id="xnav"><div class="flagbar"></div><header><div class="t"><svg viewBox="0 0 24 24" aria-hidden="true"><polygon fill="#c8202f" points="12,1 14.75,7.24 21.53,6.5 17.5,12 21.53,17.5 14.75,16.76 12,23 9.25,16.76 2.47,17.5 6.5,12 2.47,6.5 9.25,7.24"/></svg><strong>Chicago&#39;s Personal Building Permit Expeditor</strong></div>'
       b'<nav aria-label="Main"><a href="/" data-on="HOME"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10"/></svg><span class="l">Home</span><span class="s">Home</span></a><a href="/map" data-on="MAP"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14"/></svg><span class="l">Map</span><span class="s">Map</span></a><a href="/#app"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4h6v3H9zM7 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-1M8.5 14l2.5 2.5L16 11"/></svg><span class="l">My application</span><span class="s">Application</span></a><a href="/violations" data-on="VIO"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3L2 20h20L12 3zM12 10v5M12 18h.01"/></svg><span class="l">Violations</span><span class="s">Violations</span></a><a href="/leads" data-on="LEAD"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.2-.6-.6-2.2z"/></svg><span class="l">Contractors</span><span class="s">Contractors</span></a></nav></header></div>'
       b'<script>(function(){var h=document.getElementById("xnav"),f=function(){document.documentElement.style.setProperty("--xh",h.offsetHeight+"px");window.dispatchEvent(new Event("resize"))};f();addEventListener("load",f);addEventListener("resize",function(){document.documentElement.style.setProperty("--xh",h.offsetHeight+"px")})})()</script>')


def with_nav(page: bytes, on: bytes, framed: bool = False) -> bytes:
    if framed:  # the homepage embeds /map in an iframe; it already has the ribbon
        return page
    return page.replace(b"<body>", b"<body>" + NAV.replace(b'data-on="' + on + b'"', b'aria-current="page"', 1), 1) if b"<body>" in page else page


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
            msg = str(e) if os.environ.get("TAVILY_API_KEY") else "No Tavily API key is set on this server. Try one of the example chips, or add TAVILY_API_KEY to .env (see README)."
            self._send(500, json.dumps({"error": msg}).encode(), "application/json")


if __name__ == "__main__":
    import os
    if not os.environ.get("TAVILY_API_KEY"):  # .env is gitignored, so a fresh clone has no key
        print("No TAVILY_API_KEY set: the three example chips still work; other projects need a key in .env (see README).")
    print(f"Permit guide at http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
