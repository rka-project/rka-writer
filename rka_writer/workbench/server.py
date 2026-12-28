"""Loopback-only local transport. No generic proxy, file API or model access."""

from __future__ import annotations

import inspect
import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..io_utils import dump, require
from .core import Unavailable, parse
from .store import Conflict

ROOT = Path(__file__).with_name("assets")
MIME = {
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
    ".txt": "text/plain; charset=utf-8",
}
READS = (
    "papers",
    "read",
    "inspect",
    "mentions",
    "browse",
    "source",
    "handoff",
    "compare",
    "report",
    "review",
)
WRITES = (
    "create",
    "fork",
    "organize",
    "change",
    "discuss",
    "respond",
    "snapshot",
    "technical",
    "activity",
    "check",
)
ASSETS = (
    "index.html",
    "app.css",
    "app.js",
    "ui.js",
    "dialogs.js",
    "views.js",
    "trace.js",
    "impact.js",
    "icons.js",
    "mark.svg",
    "geist.woff2",
    "geist-LICENSE.txt",
    "lucide-LICENSE.txt",
)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 32

    def __init__(self, library, port=8766):
        self.library = library
        self.routes = {name: getattr(library, name) for name in (*READS, *WRITES)}
        self.routes["projects"] = library.core.projects
        self.routes["questions"] = library.core.questions
        self.token = secrets.token_urlsafe(32)
        self.assets = {"/" + name: (ROOT / name).read_bytes() for name in ASSETS}
        self.assets["/"] = self.assets.pop("/index.html").replace(
            b"__SESSION_TOKEN__", self.token.encode()
        )
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host


class Handler(BaseHTTPRequestHandler):
    server: Server
    server_version = "Writer"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        # URLs, exceptions and request bodies can contain private research.
        pass

    def _send(self, status, payload, kind="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _error(self, status, message):
        self._send(status, dump({"error": message}))

    def _host(self):
        if self.headers.get_all("Host", []) != [self.server.host]:
            return False
        if self.headers.get("Sec-Fetch-Site", "none") in {"same-origin", "none"}:
            return True
        # A link from another application can open the landing page only.
        return (
            self.command == "GET"
            and self.path == "/"
            and self.headers.get("Sec-Fetch-Mode") == "navigate"
            and self.headers.get("Sec-Fetch-Dest") == "document"
        )

    def do_GET(self):
        if not self._host():
            return self._error(403, "Use the local Writer address.")
        if self.path not in self.server.assets:
            return self._error(404, "Unknown page.")
        mime = MIME[".html" if self.path == "/" else Path(self.path).suffix]
        self._send(200, self.server.assets[self.path], mime)

    do_HEAD = do_GET

    def do_POST(self):
        if (
            not self._host()
            or self.headers.get_all("Origin", []) != [self.server.origin]
            or (self.headers.get("X-Writer-Session") != self.server.token)
        ):
            return self._error(403, "Reopen this page from the local Writer address.")
        name = self.path.removeprefix("/api/")
        if not self.path.startswith("/api/") or name not in self.server.routes:
            return self._error(404, "Unknown Writer operation.")
        if self.headers.get_content_type() != "application/json" or self.headers.get(
            "Transfer-Encoding"
        ):
            return self._error(415, "Use a JSON request.")
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or not lengths[0].isdigit()
            or len(lengths[0]) > 7
            or not 0 < int(lengths[0]) <= 262144
        ):
            return self._error(413, "Request exceeds the 256 KiB limit.")
        try:
            data = parse(self.rfile.read(int(lengths[0])))
            require(isinstance(data, dict), "Expected a JSON object.")
            route = self.server.routes[name]
            inspect.signature(route).bind(**data)
            value = route(**data)
            self._send(200, dump(value))
        except (BrokenPipeError, ConnectionResetError):
            return
        except Conflict as exc:
            self._error(409, str(exc))
        except Unavailable as exc:
            self._error(503, str(exc))
        except (
            KeyError,
            TypeError,
            AttributeError,
            IndexError,
            RecursionError,
            json.JSONDecodeError,
            UnicodeError,
        ):
            self._error(
                400, "Invalid or incomplete data. Check the form and selected sources."
            )
        except ValueError as exc:
            self._error(422, str(exc)[:350])
        except OSError:
            self._error(
                409,
                "Cannot read or save this local work. Check the library and reload.",
            )
        except Exception as exc:  # noqa: BLE001 - never send tracebacks to the browser
            print("Writer request failed", type(exc).__name__, file=sys.stderr)
            self._error(
                500,
                "Writer could not complete this request. Reload to check the latest version.",
            )
