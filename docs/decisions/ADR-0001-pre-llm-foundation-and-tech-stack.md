# ADR-0001: Pre-LLM Deterministic Foundation, MIT License, and Core Stack

- **Status:** Accepted
- **Date:** 2026-12-11

## Context

Tracewise aims to become an AI-assisted exploratory web application testing CLI, but building LLM planning before having reliable target safety, browser execution, evidence collection, and reporting creates fragile, untestable workflows that depend on paid API keys.

In addition, the project needs a clear open-source license, canonical naming, and a focused initial technology stack before accepting external contributions.

## Decision

1. **Deterministic-first pre-LLM foundation (M0–M8):** Build and harden the complete deterministic workflow (`init`, `doctor`, `scan`, `scenario`, `test`, `runs`, `replay`, `report`, and controlled `load`) before adding any LLM planner, behavioral AI profiles, or token-accounting features. No placeholder LLM modules will be added during M0–M8.
2. **Project naming:** Use `tracewise` as the repository, Python package (`src/tracewise/`), CLI executable (`tracewise`), and local workspace directory (`.tracewise/`).
3. **Open-source license:** Adopt the **MIT License** (`LICENSE`) for maximum simplicity and permissive adoption.
4. **Core technology stack:**
   - **Language & packaging:** Python (`>=3.12`) managed via `uv` and `pyproject.toml` (`src/` layout).
   - **CLI & schemas:** Typer for CLI commands; Pydantic v2 for configuration and versioned data contracts.
   - **Browser execution:** Playwright for Python with isolated browser contexts per scenario.
   - **Persistence & reporting:** SQLite (stdlib `sqlite3` with explicit schema migrations) for metadata, local filesystem for artifacts, and JSON / Markdown / auto-escaped HTML (Jinja2) for offline reports.
   - **API performance engine:** Grafana k6 as a separate, explicitly approved engine (never conflated with Playwright browser workers).
   - **Optional container runtime:** Docker and Docker Compose using pinned non-root Playwright images.

## Alternatives Considered

- **AI-first MVP:** Rejected because tests and contributor workflows would depend on LLM API keys and nondeterministic outputs before the execution/evidence contracts are stable.
- **Apache-2.0 License:** Considered for its explicit patent grant; MIT was chosen for simplicity and broad familiarity in developer CLI tooling.
- **Distributed job queue (Redis/Celery/Kubernetes) in v1:** Rejected as premature operational complexity for a local-first CLI; bounded `asyncio` concurrency meets v1 needs.
- **Locust instead of k6:** Kept as a future alternative; k6's built-in workload models and JSON summary export fit the separate API load engine cleanly.

## Consequences

- Every core feature and CI test in M0–M8 must run without a paid LLM API key or hosted backend.
- Core data models (`tracewise.core`) must remain independent of Playwright, Typer, Jinja2, and SQLite so future LLM planners (post-M8) can target the same validated contracts cleanly.
- Docker remains an official optional execution mode alongside native Python installation.
