"""Ephemeral local DemoHTTPServer fixture for isolated integration and E2E tests."""

from __future__ import annotations

import importlib.util
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

_DEMO_SERVER_PATH = Path(__file__).resolve().parents[2] / "examples" / "demo-app" / "server.py"
_SPEC = importlib.util.spec_from_file_location("tracewise_demo_app_server", _DEMO_SERVER_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MODULE
_SPEC.loader.exec_module(_MODULE)

DemoAppState = _MODULE.DemoAppState
DemoHTTPServer = _MODULE.DemoHTTPServer


@dataclass(frozen=True, slots=True)
class DemoServerHandle:
    """Running ephemeral demo server handle."""

    base_url: str
    state: DemoAppState


@pytest.fixture
def demo_server() -> Iterator[DemoServerHandle]:
    """Start DemoHTTPServer on an ephemeral localhost port and tear it down cleanly."""
    state = DemoAppState()
    server = DemoHTTPServer(("127.0.0.1", 0), state=state)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield DemoServerHandle(base_url=f"http://127.0.0.1:{port}", state=state)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
