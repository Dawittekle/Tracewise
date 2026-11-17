"""Integration tests verifying deterministic demo-app routes and state isolation."""

import json
import urllib.error
import urllib.parse
import urllib.request

import pytest
from tests.fixtures.demo_server import DemoServerHandle, demo_server

__all__ = ["demo_server"]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


@pytest.mark.integration
def test_demo_app_routes_and_state(demo_server: DemoServerHandle) -> None:
    base = demo_server.base_url
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    with direct.open(f"{base}/") as resp:
        assert resp.status == 200
        assert b"Tracewise Demo Store" in resp.read()

    with direct.open(f"{base}/products/1") as resp:
        assert resp.status == 200
        assert b"Starter Widget" in resp.read()

    with direct.open(f"{base}/api/health") as resp:
        assert resp.status == 200
        assert json.loads(resp.read()) == {"status": "ok"}

    # Verify /api/broken returns 500
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        direct.open(f"{base}/api/broken")
    assert exc_info.value.code == 500

    # Verify /redirect-external returns 302 without following
    no_redir = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with pytest.raises(urllib.error.HTTPError) as redir_info:
        no_redir.open(f"{base}/redirect-external")
    assert redir_info.value.code == 302
    assert redir_info.value.headers["Location"] == "https://example.invalid/"

    # Verify feedback POST validation and success
    bad_req = urllib.request.Request(
        f"{base}/feedback",
        data=urllib.parse.urlencode({"email": "a@b.test", "message": ""}).encode(),
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as bad_post:
        direct.open(bad_req)
    assert bad_post.value.code == 400

    good_req = urllib.request.Request(
        f"{base}/feedback",
        data=urllib.parse.urlencode({"email": "a@b.test", "message": "Great!"}).encode(),
        method="POST",
    )
    with direct.open(good_req) as ok_post:
        assert ok_post.status == 200
        assert b"Thank you for your feedback" in ok_post.read()

    assert ("POST", "/feedback") in demo_server.state.requests
