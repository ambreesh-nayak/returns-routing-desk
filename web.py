"""Serve only known static files and proxy approved local API routes."""
import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent / "web" / "dist"
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"

class Web(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, status, kind, payload):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)

    def error(self, status, message):
        self.respond(status, "text/plain; charset=utf-8", message.encode())

    def allowed_host(self):
        return self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def proxy(self, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.api_port, timeout=5)
        try:
            headers = {"Content-Type": "application/json"} if body is not None else {}
            conn.request(self.command, self.path, body, headers)
            reply = conn.getresponse()
            payload = reply.read(131073)
            if len(payload) > 131072:
                self.error(502, "API payload too large.")
            else:
                self.respond(reply.status, "application/json; charset=utf-8", payload)
        except (http.client.HTTPException, OSError):
            self.error(502, "Local API is unavailable.")
        finally:
            conn.close()

    def do_GET(self):
        if not self.allowed_host():
            self.error(403, "Use localhost.")
        elif self.path in ASSETS:
            file, mime = ASSETS[self.path]
            self.respond(200, mime + "; charset=utf-8", (ROOT / file).read_bytes())
        elif re.fullmatch(r"/assets/[A-Za-z0-9._-]+\.(js|css)", self.path):
            asset = ROOT / self.path.lstrip("/")
            mime = "text/css" if asset.suffix == ".css" else "text/javascript"
            if asset.is_file():
                self.respond(200, mime + "; charset=utf-8", asset.read_bytes())
            else:
                self.error(404, "Not found.")
        elif self.path in {"/api/records", "/api/config"}:
            self.proxy()
        else:
            self.error(404, "Not found.")

    def do_POST(self):
        self.close_connection = True
        if not self.allowed_host() or self.headers.get("Origin") != f'http://{self.headers.get("Host")}':
            self.error(403, "Only same-origin writes are allowed.")
        elif self.path != "/api/records":
            self.error(404, "Not found.")
        elif self.headers.get_content_type() != "application/json":
            self.error(415, "Send application/json.")
        elif self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            self.error(400, "A single Content-Length is required.")
        else:
            count = self.headers.get("Content-Length", "")
            if not re.fullmatch(r"[0-9]{1,10}", count) or int(count) < 1:
                self.error(400, "Invalid payload length.")
            elif int(count) > 4096:
                self.error(413, "Request too large.")
            else:
                self.proxy(self.rfile.read(int(count)))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--api-port", type=int, default=8081)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Web)
    server.api_port = args.api_port
    server.serve_forever()
