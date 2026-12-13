# Architecture Overview

Tracewise is a local-first **modular monolith** built around two isolated execution engines (Playwright for UI workflows and Grafana k6 for API load profiles) feeding a shared evidence, analysis, SQLite persistence, and offline reporting pipeline.

## High-Level Data Flow

1. **CLI & Config (`cli/`, `config/`):** Resolves workspace (`.tracewise/`), configuration precedence (`CLI > TRACEWISE_* env > YAML > defaults`), and diagnostics (`doctor`).
2. **Target Safety (`core/target_policy.py`):** Validates URL schemes, origin pinning, redirects, and DNS/IP destinations before any network or browser action.
3. **Discovery (`discovery/`):** Read-only Playwright crawler producing a versioned `ApplicationModel`.
4. **Scenarios (`scenarios/`):** Parses and validates declarative JSON/YAML `Scenario`s against the 11-action allowlist.
5. **Execution (`browser/`, `orchestration/`):** Executes scenarios in isolated `BrowserContext`s with bounded `asyncio` concurrency, approval gates, and guaranteed cleanup.
6. **Evidence & Analysis (`evidence/`, `analysis/`):** Redacts secrets, hashes artifacts, runs deterministic failure detectors, and deduplicates `Finding`s.
7. **Storage & Reporting (`storage/`, `reporting/`):** Persists runs in schema-versioned SQLite (`history.sqlite`) and renders offline JSON, Markdown, and auto-escaped HTML reports.
8. **Performance (`performance/`):** Separate k6 workflow with explicit endpoint allowlists, dry-run preview, mandatory approval, and normalized `LoadRunMetrics`.
