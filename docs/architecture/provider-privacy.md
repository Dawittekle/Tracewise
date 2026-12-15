# AI Provider Privacy, Data Controls, and Keyring Security

This document summarizes Tracewise's local-first privacy boundaries and links to each supported provider's official data-handling documentation.

---

## 1. Local-First Guarantees

- **No Tracewise proxy or hosted backend:** Requests go directly from your machine to the explicitly selected provider over TLS.
- **Data minimization (`SanitizedAppModel`):** Outbound payloads include only sanitized origin, route paths, redacted titles/headings, interactive element metadata, form field names, and optional first-party endpoint paths. Cookies, `Authorization` headers, `localStorage`/`sessionStorage`, form values, screenshots, `.zip` traces, query strings, fragments, userinfo, emails, phone numbers, and API keys are stripped before transmission.
- **Zero-network `--preview` & explicit consent:** `tracewise ai plan --preview` makes zero network calls and zero credential lookups. Live calls require interactive confirmation or `--consent-send-data`.
- **Subprocess isolation:** `build_sanitized_subprocess_env()` strips `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `TRACEWISE_AI_API_KEY`, and `*_API_KEY` / `*_SECRET_KEY` from Playwright Chromium and Grafana `k6` child environments.

---

## 2. Provider Data & Authentication Policies

| Provider | API Surface & Stateless Controls | Env Var | Official Documentation |
|---|---|---|---|
| **OpenAI** | Responses API (`responses.parse(..., store=False)`); `max_retries=0` | `OPENAI_API_KEY` | [Data Controls](https://platform.openai.com/docs/guides/your-data) · [API Pricing](https://openai.com/api/pricing/) |
| **Anthropic** | Stateless Messages API (`messages.create` with `output_config`); `max_retries=0` | `ANTHROPIC_API_KEY` | [API Data Retention](https://docs.anthropic.com/en/docs/legal-and-privacy/data-retention) · [Pricing](https://www.anthropic.com/pricing) |
| **Google Gemini** | Stateless Models API (`client.aio.models.generate_content`) | `GEMINI_API_KEY` | [Gemini API Keys](https://ai.google.dev/gemini-api/docs/api-key) · [Gemini Pricing](https://ai.google.dev/gemini-api/docs/pricing) |

> **Gemini Tier & Auth Key Note:** Google rejects unrestricted legacy keys; use a restricted Gemini Auth Key via `GEMINI_API_KEY`. On the Gemini API **Free tier**, inputs and outputs may be used by Google to improve products; use a **Paid tier** project for private applications.

---

## 3. OS Keyring Security Boundary

Tracewise persists API keys only when the active `keyring` backend is in the explicit 4-OS allowlist:
- `keyring.backends.macOS.Keyring` (macOS Keychain)
- `keyring.backends.SecretService.Keyring` (Linux Secret Service / GNOME Keyring)
- `keyring.backends.kwallet.DBusKeyring` / `DBusKeyringKWallet4` (Linux KWallet)
- `keyring.backends.Windows.WinVaultKeyring` (Windows Credential Locker)

Headless containers, `PlaintextKeyring`, `keyrings.alt`, `fail`, `null`, `ChainerBackend`, and locked/zero-priority backends fail closed. Use environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`) in CI or Docker.
