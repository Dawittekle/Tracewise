# Evidence Model & Redaction Specification (`schema_version: 1`)

Every finding in Tracewise must trace back to sanitized `EvidenceRecord`s and integrity-hashed `EvidenceArtifact`s.

## Contracts (`schema_version: 1`)

- **`EvidenceArtifact`**: `id`, `kind` (`screenshot | trace | http_log | console_log | perf_summary`), `relative_path` (relative to `.tracewise/runs/<run_id>/`), `sha256`, `byte_size`, `redacted`, `may_contain_visible_pii`.
- **`EvidenceRecord`**: `id`, `run_id`, `scenario_id`, `step_index`, `timestamp`, `kind`, `url` (query-redacted), `detail` (text-redacted), `artifact_ids`, `redacted`.

## Secret Redaction Rules

1. **Headers:** `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, `X-Auth-Token`, and `X-CSRF-Token` values are replaced with `[REDACTED]`.
2. **URL query parameters:** `token`, `access_token`, `refresh_token`, `id_token`, `api_key`, `apikey`, `key`, `secret`, `password`, `passwd`, `session`, `session_id`, and `sig` are replaced with `[REDACTED]`.
3. **Text & exceptions:** Bearer tokens, JWTs (`eyJ...`), and inline secret key-value pairs are scrubbed with `[REDACTED]`.
4. **Password inputs:** `fill` actions targeting password/secret inputs mark `value_redacted: true` and never persist the plaintext input.

## Privacy Notice for Screenshots and Traces

Screenshots and Playwright `.zip` traces capture visual pixels and DOM snapshots, so they may contain visible PII or synthetic secrets rendered on screen (`may_contain_visible_pii: true`). Use `--no-traces` (or `report.include_traces: false`) when recording traces is undesirable.
