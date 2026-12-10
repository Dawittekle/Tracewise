# Performance Profile Specification (`schema_version: 1`)

Tracewise keeps API load testing (Grafana k6) strictly separate from Playwright browser execution.

## Schema Reference (`schema_version: 1`)

- `schema_version`: Always `1`.
- `id`: `^[A-Za-z0-9_-]{1,64}$`.
- `name`: Human-readable profile title.
- `target_base_url`: Authorized `http(s)` target URL validated by `TargetScope`.
- `endpoints[]`: Explicit allowlist of `1..20` `{ method, path, json_body? }` targets (relative `/path` only).
- `vus`: Virtual users (`1..50`, default `5`).
- `duration_seconds`: Test duration in seconds (`1..60`, default `10`).
- `max_rps`: Optional requests-per-second ceiling (`1..200`).
- `thresholds`: `{ p95_ms, max_error_rate }`.

## Safety Guarantees

- No arbitrary JavaScript is accepted in profiles; k6 scripts are generated from a static template using JSON-encoded parameters.
- Profiles are previewed in `--dry-run` mode and require explicit approval before execution.
