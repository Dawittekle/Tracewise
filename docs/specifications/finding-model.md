# Finding Model & Classification Specification (`schema_version: 1`)

Tracewise separates **status**, **severity**, and **confidence** on every `Finding`.

## Core Fields (`schema_version: 1`)

- `id`: Sequential display identifier (`FND-001`, ...).
- `fingerprint`: Stable SHA-256 hash of `(category, normalized_route, normalized_signature)`.
- `status`: `confirmed | suspected | recommendation` (`confirmed` requires `>= 1` `evidence_id`).
- `severity`: `critical | high | medium | low | informational`.
- `confidence`: `high | medium | low`.
- `occurrence_count`, `scenario_ids`, `evidence_ids`, `reproduction_steps`, `environment`, `suggested_next_action`.

## Classification Rules

| Category | Status | Severity | Confidence |
|---|---|---|---|
| `assertion_failure` | `confirmed` | `high` | `high` |
| `pageerror` | `confirmed` | `high` | `high` |
| `http_5xx` | `confirmed` | `high` | `high` |
| `policy_blocked` | `confirmed` | `medium` | `high` |
| `http_4xx` / `execution_error` / `timeout` | `suspected` | `medium` | `medium` |
| `console_error` | `suspected` | `low` | `medium` |
| `environment_error` (e.g., `ERR_CONNECTION_REFUSED`) | `suspected` | `informational` | `high` |

Environment errors are never reported as confirmed high/critical application defects.
