# AI-Assisted Scenario Planning (Optional BYOK)

Tracewise's deterministic core (`scan`, `scenario`, `test`, `replay`, `report`, `load`) runs completely without an LLM API key or optional AI dependencies. When you want Tracewise to propose draft scenarios from a scanned `ApplicationModel`, you can opt into BYOK (Bring Your Own Key) AI planning.

**Core invariant:** AI proposes draft scenarios; Tracewise validates them locally against `TargetScope` and the 11-action allowlist; you review and accept them; the deterministic Playwright engine executes them.

---

## 1. Installing Optional AI Extras

Install only the provider(s) you use:

```bash
# OpenAI + OS keyring support
uv sync --extra ai-openai --extra ai-keyring

# Anthropic + OS keyring support
uv sync --extra ai-anthropic --extra ai-keyring

# Google Gemini + OS keyring support
uv sync --extra ai-gemini --extra ai-keyring

# Or all supported AI extras
uv sync --extra ai
```

---

## 2. Managing BYOK Credentials

Tracewise resolves credentials in this order:
1. Provider environment variable (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY`)
2. Approved OS keyring backend (`macOS Keychain`, Linux `SecretService` / `KWallet`, `Windows Credential Locker`)
3. Interactive hidden prompt (`getpass`) when explicitly permitted

Plaintext, `fail`, `null`, `Chainer`, and unknown keyring backends fail closed. API keys are never accepted as CLI flags or stored in `config.yaml` or SQLite.

```bash
# Store a key via hidden TTY prompt in your OS keyring
tracewise ai auth add openai

# Inspect credential & SDK status (never prints key fragments)
tracewise ai auth status

# Remove a stored key
tracewise ai auth remove openai

# Inspect curated pinned models and capabilities
tracewise ai providers
```

---

## 3. Previewing and Generating Draft Plans

Always scan your target first, then preview the minimized outbound payload offline:

```bash
# 1. Read-only discovery
tracewise scan http://127.0.0.1:8000

# 2. Zero-network preview (shows exact SanitizedAppModel, host, privacy notice, and max USD)
tracewise ai plan --provider openai --preview

# 3. Generate a draft CandidatePlan (interactive confirmation, or --consent-send-data in CI)
tracewise ai plan \
  --provider openai \
  --model gpt-5.4-mini \
  --goal "Verify login validation and item checkout flows" \
  --profile first_time_user \
  --profile edge_case_user \
  --exclude-route "/admin/*" \
  --max-usd 0.25 \
  --consent-send-data
```

---

## 4. Reviewing, Accepting, and Executing Plans

Generated plans are saved as non-executable drafts in `.tracewise/plans/<plan_id>.json`:

```bash
# List draft plans
tracewise ai plans list

# Inspect valid and quarantined proposals
tracewise ai plans show <plan_id>

# Promote accepted scenarios into .tracewise/scenarios/
tracewise ai plans accept <plan_id>

# Execute via the standard deterministic Playwright engine
tracewise test --target http://127.0.0.1:8000 --approve-risky
```

---

## 5. Inspecting Token Usage & Estimated Costs

```bash
tracewise ai usage
tracewise ai usage --provider openai --json
```

> **Note:** Estimated provider cost (USD) is a local calculation from Tracewise's bundled versioned pricing catalog, not a provider invoice. Unknown models report `cost unavailable` rather than `$0.00`.
