"""Safe, JSON-parameterized Grafana k6 JavaScript template generator."""

from __future__ import annotations

import json

from tracewise.core.performance import LoadProfile
from tracewise.core.target_policy import extract_origin

_K6_TEMPLATE = """import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_ORIGIN = __BASE_ORIGIN_JSON__;
const ENDPOINTS = __ENDPOINTS_JSON__;

export const options = __OPTIONS_JSON__;

export default function () {
  for (const ep of ENDPOINTS) {
    const url = `${BASE_ORIGIN}${ep.path}`;
    const params = ep.json_body !== null
      ? { headers: { 'Content-Type': 'application/json' } }
      : undefined;
    const body = ep.json_body !== null ? JSON.stringify(ep.json_body) : null;
    const res = http.request(ep.method, url, body, params);
    check(res, {
      'status < 500': (r) => r.status < 500,
    });
  }
  sleep(0.1);
}
"""


def generate_k6_script(profile: LoadProfile) -> str:
    """Render a deterministic k6 script using strict JSON serialization."""
    base_origin = extract_origin(profile.target_base_url)
    endpoints_payload = [
        {
            "method": ep.method,
            "path": ep.path,
            "json_body": ep.json_body,
        }
        for ep in profile.endpoints
    ]

    options: dict[str, object] = {
        "vus": profile.vus,
        "duration": f"{profile.duration_seconds}s",
        "thresholds": {
            "http_req_duration": [f"p(95)<{profile.thresholds.p95_ms}"],
            "http_req_failed": [f"rate<{profile.thresholds.max_error_rate}"],
        },
    }
    if profile.max_rps is not None:
        options["rps"] = profile.max_rps

    script = _K6_TEMPLATE.replace("__BASE_ORIGIN_JSON__", json.dumps(base_origin))
    script = script.replace("__ENDPOINTS_JSON__", json.dumps(endpoints_payload, indent=2))
    script = script.replace("__OPTIONS_JSON__", json.dumps(options, indent=2))
    return script
