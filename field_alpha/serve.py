"""Local synthetic notebook only. Run with python field_alpha/serve.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOST, PORT = "127.0.0.1", 8236
FILES = {
    "/": (ROOT / "index.html", "text/html; charset=utf-8"),
    "/alpha.css": (ROOT / "alpha.css", "text/css"),
    "/fixtures.js": (ROOT / "fixtures.js", "text/javascript"),
    "/guide.js": (ROOT / "guide.js", "text/javascript"),
    "/portfolio.js": (ROOT / "portfolio.js", "text/javascript"),
    "/alpha.js": (ROOT / "alpha.js", "text/javascript"),
    "/woodland.png": (ROOT / "woodland.png", "image/png"),
    "/life.js": (ROOT.parent / "terrarium-life.js", "text/javascript"),
}


class Shell(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass  # No user-supplied URLs in access logs.

    def do_GET(self):
        # Ignore only the query. Keep the exact, undecoded allowlisted path.
        resource = self.path.partition("?")[0]
        if self.headers.get("Host") != f"{HOST}:{PORT}" or resource not in FILES:
            self.send_error(404)
            return
        path, mime = FILES[resource]
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'none'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'; worker-src 'none'"))
        self.send_header("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Shell) as server:
        print(f"TERRA Field Alpha  http://{HOST}:{PORT}/", flush=True)
        server.serve_forever()
