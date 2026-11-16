"""Deterministic local fixture web application for Tracewise tests and demos.

Uses only the Python standard library so it adds zero runtime dependencies.
"""

from __future__ import annotations

import argparse
import html
import json
import signal
import sys
import threading
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

PRODUCTS: dict[str, dict[str, str]] = {
    "1": {"id": "1", "name": "Starter Widget", "price": "$19.00"},
    "2": {"id": "2", "name": "Pro Inspector", "price": "$49.00"},
}


@dataclass
class DemoAppState:
    """In-memory resettable state for deterministic test runs."""

    lock: threading.Lock = field(default_factory=threading.Lock)
    requests: list[tuple[str, str]] = field(default_factory=list)
    feedback_submissions: list[dict[str, str]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(
        default_factory=lambda: [
            {"id": 1, "name": "Alpha"},
            {"id": 2, "name": "Beta"},
        ]
    )

    def reset(self) -> None:
        with self.lock:
            self.requests.clear()
            self.feedback_submissions.clear()
            self.items = [
                {"id": 1, "name": "Alpha"},
                {"id": 2, "name": "Beta"},
            ]

    def record_request(self, method: str, path: str) -> None:
        with self.lock:
            self.requests.append((method, path))


def _page(title: str, body: str, *, raw_title: str | None = None) -> bytes:
    title_html = raw_title if raw_title is not None else html.escape(title)
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{title_html}</title>
</head>
<body>
  <header>
    <nav aria-label="Main navigation">
      <a href="/">Home</a>
      <a href="/products">Products</a>
      <a href="/feedback">Feedback</a>
      <a href="/login">Login</a>
      <a href="/broken">Broken Page</a>
    </nav>
  </header>
  <main>
{body}
  </main>
</body>
</html>
"""
    return doc.encode("utf-8")


class DemoHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer carrying resettable DemoAppState."""

    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], state: DemoAppState | None = None) -> None:
        self.app_state = state or DemoAppState()
        super().__init__(server_address, DemoRequestHandler)


class DemoRequestHandler(BaseHTTPRequestHandler):
    """Deterministic HTTP handler for Tracewise fixture routes."""

    server: DemoHTTPServer

    def log_message(self, format: str, *args: object) -> None:
        # Suppress noisy stderr access logs during pytest runs.
        return

    def _send_bytes(
        self,
        status: int,
        content_type: str,
        payload: bytes,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, data: Any) -> None:
        payload = json.dumps(data).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", payload)

    def _read_body(self) -> bytes:
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = max(0, min(int(length_str), 65_536))
        except ValueError:
            length = 0
        return self.rfile.read(length) if length else b""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        state = self.server.app_state
        if not path.startswith("/__"):
            state.record_request("GET", path)

        if path == "/":
            body = (
                "    <h1>Tracewise Demo Store</h1>\n"
                "    <p>Deterministic sample application for testing.</p>\n"
                '    <a href="/products" data-testid="browse-products">Browse products</a>\n'
                '    <a href="/xss-title">XSS Title Fixture</a>\n'
                '    <a href="/redirect-external">External Redirect</a>\n'
            )
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Home", body))
            return

        if path == "/products":
            items_html = "\n".join(
                f'      <li><a href="/products/{p["id"]}">{html.escape(p["name"])}</a></li>'
                for p in PRODUCTS.values()
            )
            body = f"    <h1>Products</h1>\n    <ul>\n{items_html}\n    </ul>\n"
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Products", body))
            return

        if path.startswith("/products/"):
            prod_id = path.removeprefix("/products/").strip("/")
            product = PRODUCTS.get(prod_id)
            if product is None:
                self._send_bytes(
                    HTTPStatus.NOT_FOUND,
                    "text/html; charset=utf-8",
                    _page("Not Found", "    <h1>Product not found</h1>\n"),
                )
                return
            body = (
                "    <h1>Product details</h1>\n"
                f'    <p data-testid="product-name">{html.escape(product["name"])}</p>\n'
                f'    <p data-testid="product-price">{html.escape(product["price"])}</p>\n'
                '    <a href="/products">Back to products</a>\n'
            )
            self._send_bytes(
                HTTPStatus.OK,
                "text/html; charset=utf-8",
                _page(product["name"], body),
            )
            return

        if path == "/feedback":
            body = (
                "    <h1>Feedback</h1>\n"
                '    <form method="post" action="/feedback">\n'
                '      <label for="email">Email</label>\n'
                '      <input id="email" name="email" type="email" />\n'
                '      <label for="topic">Topic</label>\n'
                '      <select id="topic" name="topic">\n'
                '        <option value="bug">Bug</option>\n'
                '        <option value="idea">Idea</option>\n'
                "      </select>\n"
                '      <label for="subscribe">\n'
                '        <input id="subscribe" name="subscribe" type="checkbox" /> Subscribe\n'
                "      </label>\n"
                '      <label for="message">Message</label>\n'
                '      <textarea id="message" name="message"></textarea>\n'
                '      <button type="submit">Send feedback</button>\n'
                "    </form>\n"
            )
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Feedback", body))
            return

        if path == "/login":
            body = (
                "    <h1>Login</h1>\n"
                '    <form method="post" action="/login">\n'
                '      <label for="login-email">Email</label>\n'
                '      <input id="login-email" name="email" type="email" />\n'
                '      <label for="login-password">Password</label>\n'
                '      <input id="login-password" name="password" type="password" />\n'
                '      <button type="submit">Sign in</button>\n'
                "    </form>\n"
            )
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Login", body))
            return

        if path == "/broken":
            body = (
                "    <h1>Broken Diagnostics Page</h1>\n"
                '    <p id="status">Loading...</p>\n'
                "    <script>\n"
                "      fetch('/api/broken').catch(() => {});\n"
                "      setTimeout(() => { throw new Error('Demo unhandled pageerror'); }, 10);\n"
                "    </script>\n"
            )
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Broken", body))
            return

        if path == "/xss-title":
            raw_xss = "<script>alert('xss')</script><img src=x onerror=alert(1)>"
            body = f"    <h1>{raw_xss}</h1>\n    <p>Untrusted title fixture.</p>\n"
            self._send_bytes(
                HTTPStatus.OK,
                "text/html; charset=utf-8",
                _page("XSS", body, raw_title=raw_xss),
            )
            return

        if path == "/redirect-external":
            self._send_bytes(
                HTTPStatus.FOUND,
                "text/plain; charset=utf-8",
                b"Redirecting...",
                extra_headers={"Location": "https://example.invalid/"},
            )
            return

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return

        if path == "/api/items":
            with state.lock:
                self._send_json(HTTPStatus.OK, {"items": list(state.items)})
            return

        if path == "/api/broken":
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Intentional demo 500"})
            return

        if path == "/api/slow":
            qs = parse_qs(parsed.query)
            try:
                delay_ms = max(0, min(int(qs.get("delay_ms", ["100"])[0]), 2_000))
            except ValueError:
                delay_ms = 100
            time.sleep(delay_ms / 1000.0)
            self._send_json(HTTPStatus.OK, {"delayed_ms": delay_ms})
            return

        if path == "/__requests":
            with state.lock:
                self._send_json(HTTPStatus.OK, {"requests": list(state.requests)})
            return

        self._send_bytes(
            HTTPStatus.NOT_FOUND,
            "text/html; charset=utf-8",
            _page("Not Found", "    <h1>Not Found</h1>\n"),
        )

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        state = self.server.app_state
        if not path.startswith("/__"):
            state.record_request("POST", path)

        if path == "/__reset":
            state.reset()
            self._send_json(HTTPStatus.OK, {"reset": True})
            return

        raw_body = self._read_body().decode("utf-8", errors="replace")

        if path == "/feedback":
            form = parse_qs(raw_body)
            message = (form.get("message") or [""])[0].strip()
            email = (form.get("email") or [""])[0].strip()
            if not message:
                body = (
                    "    <h1>Feedback</h1>\n"
                    '    <p role="alert">Message is required.</p>\n'
                    '    <a href="/feedback">Try again</a>\n'
                )
                self._send_bytes(
                    HTTPStatus.BAD_REQUEST,
                    "text/html; charset=utf-8",
                    _page("Feedback Error", body),
                )
                return

            with state.lock:
                state.feedback_submissions.append({"email": email, "message": message})
            body = (
                "    <h1>Feedback Received</h1>\n"
                '    <p data-testid="feedback-success">Thank you for your feedback.</p>\n'
            )
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Submitted", body))
            return

        if path == "/login":
            form = parse_qs(raw_body)
            email = (form.get("email") or [""])[0].strip()
            password = (form.get("password") or [""])[0]
            if email == "demo@example.test" and password == "demo-secret-123":
                body = (
                    "    <h1>Welcome</h1>\n"
                    '    <p data-testid="login-success">Signed in as demo@example.test</p>\n'
                )
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", _page("Welcome", body))
                return

            body = '    <h1>Login</h1>\n    <p role="alert">Invalid credentials.</p>\n'
            self._send_bytes(
                HTTPStatus.UNAUTHORIZED,
                "text/html; charset=utf-8",
                _page("Login Failed", body),
            )
            return

        if path == "/api/items":
            try:
                payload = json.loads(raw_body or "{}")
            except json.JSONDecodeError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON"})
                return
            name = str(payload.get("name", "")).strip()
            if not name:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "name is required"})
                return
            with state.lock:
                new_item = {"id": len(state.items) + 1, "name": name}
                state.items.append(new_item)
            self._send_json(HTTPStatus.CREATED, new_item)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown POST endpoint"})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Tracewise demo web application.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    server = DemoHTTPServer((args.host, args.port))

    def _shutdown(_signum: int, _frame: object) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    print(f"Demo app listening on http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
