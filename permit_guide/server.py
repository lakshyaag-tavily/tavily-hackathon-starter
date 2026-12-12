"""Local web UI for the permit guide. Keeps the Tavily key server-side.

    uv run --env-file .env python permit_guide/server.py   ->  http://127.0.0.1:8765
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from guide import find_architects, find_contractors, research

PAGE_FILE = Path(__file__).parent / "index.html"  # read per request so design edits show on refresh


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE_FILE.read_bytes(), "text/html; charset=utf-8")
        elif self.path.split("?")[0] == "/violations":
            self._send(200, (Path(__file__).parent / "violations.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/map":  # built by map_311.py; read per request so a rebuild shows without a restart
            f = Path(__file__).parent / "311_map.html"
            if f.exists():
                self._send(200, f.read_bytes(), "text/html; charset=utf-8")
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
