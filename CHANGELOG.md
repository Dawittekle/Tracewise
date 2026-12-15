# Changelog

All notable changes to Tracewise will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once `0.1.0` is released.

## [Unreleased]

### Added
- **Brand Asset Library (`docs/brand/`):** Canonical SVG symbol/lockup variants, standard transparent PNG exports (`16..512` px + `1280×640` GitHub social preview), `BRAND_GUIDE.md`, and bundled IBM Plex WOFF2 fonts with SIL Open Font License 1.1 notices.
- **CLI Presentation & Progress:** Direct `rich` theme/console layer (`--no-color`, `NO_COLOR`, `TERM=dumb`/`unknown`, TTY detection), trace-inspired live status indicator for long-running commands, and strict `--json` stdout purity.
- **Offline HTML Report Identity:** Warm Paper (`#F5F4EF`) and Deep Ink (`#11161B`) light, dark, and print stylesheets with embedded SVG mark and offline IBM Plex WOFF2 typography.
- **Packaging:** Excluded `docs/brand/source/full_size.png` and `mydocs/**` from source distributions while bundling runtime reporting assets cleanly in wheels.
- **Optional BYOK AI Scenario Planning (`M9`–`M14`):**
  - Added optional extras (`ai-keyring`, `ai-openai`, `ai-anthropic`, `ai-gemini`, `ai`) keeping the default install free of LLM SDKs.
  - Added fail-closed 4-OS keyring allowlist, `GEMINI_API_KEY` policy, and Playwright/`k6` subprocess env scrubbing (`src/tracewise/credentials/`).
  - Added direct stateless `OpenAIAdapter` (`store=False`), `AnthropicAdapter`, and `GeminiAdapter` with bounded transient retries and no-retry read timeouts (`src/tracewise/llm/`).
  - Added `SanitizedAppModel` minimization, zero-network `--preview`, `--consent-send-data` gate, deterministic risk/quarantine validator, and `.tracewise/plans/` draft workflow (`src/tracewise/planning/`).
  - Added SQLite `v3` (`llm_requests`, `ai_plans`), versioned `pricing_catalog.json`, pre-call USD budget circuit breakers, `tracewise ai {auth,providers,plan,plans,usage}`, and optional BYOK usage section in offline reports.

## [0.1.0a1] - 2026-12-13

### Added
- **CLI & Config (`M1`):** `tracewise` package (`src/tracewise/`), `TracewiseConfig` (`version: 1`) with strict precedence (`CLI > TRACEWISE_* > YAML > defaults`), `init`, `doctor`, GitHub Actions CI, and optional non-root Playwright Docker runtime (`Dockerfile`, `compose.yaml`, `.dockerignore`).
- **Target Safety & Discovery (`M2`):** URL/origin/redirect/DNS/IP SSRF guardrails (`target_policy`), zero-dependency `examples/demo-app/`, and read-only `tracewise scan` outputting versioned `ApplicationModel`.
- **Deterministic Scenarios (`M3`):** Versioned `Scenario` contract with 11 allowlisted actions, `examples/scenarios/`, and `tracewise scenario validate|list|show`.
- **Browser Execution (`M4`):** Isolated Playwright `BrowserContext` per scenario, bounded async worker pool (`1..8`), cancellation cleanup, approval gate (`--approve-risky`), and `tracewise test`.
- **Evidence & Findings (`M5`):** Header/URL/text/password redaction, SHA-256 artifact store, deterministic failure detectors separating environment errors from app defects, and fingerprint deduplication.
- **SQLite History & Reports (`M6`):** Schema-versioned SQLite `history.sqlite`, `tracewise runs {list,show,latest,prune}`, `tracewise replay`, and offline JSON, Markdown, and XSS-safe HTML reports (`tracewise report`).
- **Controlled Performance Testing (`M7`):** Versioned `LoadProfile`, JSON-parameterized k6 script generator, `--dry-run`, explicit approval gate, normalized `LoadRunMetrics`, separated report section, and `tracewise load`.
- **Governance & Docs (`M0`, `M8`):** MIT `LICENSE`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.github/` templates, `docs/CONTRIBUTING.md`, `docs/PROJECT_GUIDE.md`, architecture/spec docs, and user guides.
