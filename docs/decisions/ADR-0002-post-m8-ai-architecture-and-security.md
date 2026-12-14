# ADR-0002: Post-M8 AI Architecture, BYOK Security, and Provider Strategy

- **Status:** Accepted
- **Date:** 2026-12-14
- **Supersedes (partial):** Pre-LLM module hold in [ADR-0001](ADR-0001-pre-llm-foundation-and-tech-stack.md) for post-M8 phases (`M9–M14`)

## Context

With the deterministic M0–M8 foundation (`0.1.0a1`) complete, Tracewise is ready to layer optional BYOK AI-assisted scenario planning onto its existing `ApplicationModel` and `Scenario` v1 contracts without weakening target safety, offline reporting, or zero-key deterministic workflows.

## Decision

1. **Core Invariant:** AI proposes scenarios; Tracewise validates them strictly against `Scenario` v1 and `TargetScope`; the developer reviews and approves them; the existing deterministic Playwright engine executes them. AI never controls the browser, shell, filesystem, or network directly.
2. **Direct Official SDKs via Optional Extras:** Integrate OpenAI (`openai`), Anthropic (`anthropic`), and Google Gemini (`google-genai`) sequentially (`OpenAI` first, then `Anthropic` and `Gemini`) behind a common `LLMProvider` async protocol (`src/tracewise/llm/`). Keep all provider SDKs and `keyring` optional extras so non-AI commands (`init`, `doctor`, `scan`, `scenario`, `test`, `replay`, `report`, `load`, `runs`) never import or require them.
3. **Reject LiteLLM in v1:** Direct SDKs preserve provider-native structured outputs (`store=False` Responses API, Anthropic `output_config`/`messages.parse`, stateless Gemini `models.generate_content`), refusal/truncation states, exact cached/thinking token categories, and minimal supply-chain surface.
4. **Fail-Closed Credentials & Subprocess Isolation:** Resolve keys strictly via `env var -> allowlisted OS keyring -> hidden one-shot getpass`. Enforce an explicit 4-OS backend allowlist (`macOS.Keyring`, `SecretService.Keyring`, `kwallet.DBusKeyring`/`DBusKeyringKWallet4`, `Windows.WinVaultKeyring`); refuse plaintext/null/unknown/Chainer/headless backends without fallback files. Strip all provider keys from child Playwright and `k6` subprocess environments.
5. **Split Wire vs. Execution Contracts:** Keep `Scenario` (`schema_version: 1`) unchanged for execution. Generate structured proposals through a provider-compatible `ProposedScenarioResponse` wire schema (omitting `dict` metadata and authoritative `risk`/`requires_approval`), recompute `risk` deterministically locally, and persist drafts in `.tracewise/plans/`.
6. **Data Minimization, Consent & Usage Accounting:** Project `ApplicationModel` through a minimal `SanitizedAppModel` allowlist, provide zero-network `--preview` and explicit interactive/CI consent (`--consent-send-data`), and record normalized `LLMUsageRecord` metadata (with versioned USD pricing snapshots or `"unavailable"`) in SQLite `v3` from the first real provider call.

## Consequences

- `src/tracewise/core/` remains pure stdlib + Pydantic v2 (no SDK, `keyring`, `httpx`, or `rich` imports).
- Normal CI and all M0–M8 workflows continue to run with zero API keys, zero provider SDKs, and zero outbound LLM requests.
- Provider policy links and pricing catalogs require explicit maintenance on each release.
