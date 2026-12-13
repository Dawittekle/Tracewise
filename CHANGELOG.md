# Changelog

All notable changes to Tracewise will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) once `0.1.0` is released.

## [Unreleased]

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
