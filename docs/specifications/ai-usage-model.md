# AI Usage & Cost Ledger Specification

Every provider request (including refusals, truncations, rate limits, and ambiguous timeouts) records a normalized `LLMUsageRecord` in SQLite (`llm_requests` in schema `v3`).

## 1. Normalized Usage Fields

- **Identity & Status:** `request_id`, optional `plan_id`, optional `provider_request_id`, `started_at`, `duration_ms`, `task_type`, `provider`, exact `model_id`, `status` (`ok | refusal | incomplete | rate_limited | auth_error | timeout_ambiguous | error`), `attempt_count`, sanitized `error_code`.
- **Token Counts (`int | None`, never fabricated when omitted):**
  - `input_tokens`, `cached_input_tokens`, `cache_write_tokens`
  - `output_tokens`, `reasoning_tokens`, `tool_tokens`, `provider_total_tokens`
  - `native_usage_summary`: bounded flat key-value map preserving vendor field names.
- **Reproducibility & Cost Snapshot:**
  - `prompt_template_version`, `payload_sha256`, `plan_schema_version`.
  - `estimated_cost_usd` (decimal string or `null`), `currency` (`"USD"`), `pricing_catalog_version`, `pricing_effective_date`, `cost_status` (`estimated | partial | unavailable`).

## 2. Pricing & Retry Invariants

- Unknown model or unpriced token dimensions yield `cost_status = "unavailable"` and `estimated_cost_usd = null` (displayed as `cost unavailable`, never `$0`).
- Stored estimates are snapshots; catalog updates never rewrite historical totals.
- All estimates are explicitly labeled **estimated provider cost** (not an invoice).
- SDK internal retries are disabled (`max_retries=0`); ambiguous read timeouts are **not** auto-retried (`timeout_ambiguous`).
