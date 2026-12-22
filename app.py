#!/usr/bin/env python3
"""Serves the chat page and forwards requests to a local Ollama. No dependencies."""
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
PORT = int(os.environ.get("PORT", "8000"))
PAGE = Path(__file__).with_name("index.html")


class Handler(BaseHTTPRequestHandler):
    def local(self):
        # Reject other host names (blocks DNS rebinding).
        return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")

    def reply(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def forward(self, data=None):
        req = urllib.request.Request(OLLAMA + self.path, data, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as res:
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                for line in res:  # stream tokens as they arrive
                    self.wfile.write(line)
                    self.wfile.flush()
        except urllib.error.HTTPError as e:
            self.reply(e.code, "application/json", e.read())
        except urllib.error.URLError:
            self.reply(502, "application/json", b'{"error":"Ollama is not running. Start it with: ollama serve"}')
        except (BrokenPipeError, ConnectionResetError):
            pass  # user pressed Stop

    def do_GET(self):
        if not self.local():
            self.send_error(403)
        elif self.path == "/":
            self.reply(200, "text/html; charset=utf-8", PAGE.read_bytes())
        elif self.path == "/api/tags":
            self.forward()
        else:
            self.send_error(404)

    def do_POST(self):
        # Requiring JSON stops other websites from posting here without a preflight.
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            self.send_error(403)
        elif self.path == "/api/chat":
            self.forward(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        else:
            self.send_error(404)


if __name__ == "__main__":
    print(f"Gemma chat on http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
