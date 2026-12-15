# AI Security & Privacy Model (Post-M8)

Tracewise's optional AI scenario planner operates strictly **local-first** (BYOK): requests travel directly from the developer's machine to the explicitly chosen provider over verified TLS, with zero Tracewise proxy, backend, or key vault.

## 1. Threat Boundaries (OWASP LLM Top 10 2025)

- **Indirect Prompt Injection (`LLM01`):** Discovered page titles, headings, link labels, button text, and route paths are untrusted input. The planner uses **zero model tools** (`LLM06`—no browser, shell, filesystem, HTTP, or MCP access), isolates untrusted DOM strings inside explicit `<untrusted_app_metadata>` delimiters, and treats all model output as untrusted data (`LLM05`).
- **Local Deterministic Enforcement (`LLM05` / `LLM06`):** Every AI proposal is converted locally into `Scenario` (`schema_version: 1`) and validated by `validate_scenario()` and `TargetScope` (SSRF/DNS/origin guardrails). Tracewise recomputes `risk` and `requires_approval` deterministically—models cannot downgrade risk, expand `allowed_origins`, enable private networks, or auto-execute plans.
- **Credential & Subprocess Isolation (`LLM02`):**
  - API keys are never accepted as CLI flags, written to `config.yaml`/SQLite/reports/traces/logs, or printed in fragments.
  - Persistent local storage uses only an explicitly allowlisted OS keyring (`macOS Keychain`, `SecretService`, `KWallet`, `WinVaultKeyring`) and fails closed on plaintext, null, `ChainerBackend`, or headless/container backends.
  - Child Playwright and `k6` processes receive a sanitized environment with provider API key variables stripped.

## 2. Outbound Data Minimization & Consent

- Only a minimal `SanitizedAppModel` allowlist (normalized paths, redacted/truncated headings, semantic control metadata, form field names without values, and passive API paths) plus the user's goal/profile are transmitted.
- Cookies, auth headers, tokens, form values, passwords, screenshots, traces, query strings, URL fragments, and `DiscoveryWarning` URLs are excluded by default.
- `--preview` displays the provider, exact model ID, API endpoint, retention notes, excluded categories, and exact JSON payload offline with **zero** network or key access.
- Live requests require explicit TTY confirmation or `--consent-send-data` in CI.
