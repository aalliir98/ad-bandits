"""Launch a loopback-only simulation dashboard or build its offline HTML edition."""
import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .data import REPORTS, bundle, compare

ROOT = Path(__file__).parent
OUTPUT = REPORTS / "phase6" / "dashboard-fa.html"
DETAILS = {f"/phase{i}/compare-fa.html": REPORTS / f"phase{i}" / "compare-fa.html"
           for i in range(2, 6)}


def page(data, live):
    def read(name):
        return (ROOT / name).read_text(encoding="utf-8")
    payload = json.dumps({**data, "live": live}, separators=(",", ":"), allow_nan=False)
    return (read("index.html").replace("__CSS__", read("style.css"))
            .replace("__SCRIPT__", read("app.js"))
            .replace("__DATA__", payload.replace("<", "\\u003c")))


def build():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(page(bundle(), False), encoding="utf-8")
    print(OUTPUT)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def send(self, code, body, mime="application/json"):
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send(200, self.server.html, "text/html")
        elif path in DETAILS:
            self.send(200, DETAILS[path].read_text(encoding="utf-8"), "text/html")
        else:
            self.send(404, "{}")

    def do_POST(self):
        if self.path != "/api/simulate":
            return self.send(404, "{}")
        host = self.headers.get("Host", "")
        if (host not in (f"127.0.0.1:{self.server.server_port}",
                         f"localhost:{self.server.server_port}")
                or self.headers.get("Origin", "http://" + host) != "http://" + host):
            return self.send(403, "{}")
        if self.headers.get_content_type() != "application/json":
            return self.send(415, "{}")
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 4096:
                return self.send(413, "{}")
            config = json.loads(self.rfile.read(n))
            if not self.server.slot.acquire(blocking=False):
                return self.send(429, "{}")
            try:
                result = compare(config)
            finally:
                self.server.slot.release()
            self.send(200, json.dumps(result, allow_nan=False))
        except (ValueError, RecursionError):
            self.send(400, '{"error":"invalid simulation settings"}')


def server(port, html):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.html = html
    httpd.slot = threading.Lock()
    return httpd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Generate the portable HTML demo")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the local URL in your browser")
    args = parser.parse_args()
    if args.build:
        return build()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port between 0 and 65535")
    with server(args.port, page(bundle(live=True), True)) as httpd:
        url = f"http://127.0.0.1:{httpd.server_port}/"
        print(f"AdLab dashboard  {url}  (Ctrl+C to stop)", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
