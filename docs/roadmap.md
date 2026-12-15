# Tracewise Public Roadmap

Tracewise is developed in capability-based milestones. The first major phase (**M0–M8**) builds a complete, deterministic, local-first testing CLI that runs without an LLM API key, hosted account, or cloud service. AI-assisted scenario planning and analysis are intentionally deferred until after M8 so the execution, safety, evidence, and reporting contracts are solid first.

## Pre-LLM Foundation (M0–M8 — Implemented in `0.1.0a1`)

- **M0 — Product Definition, Documentation, and Governance** *(Complete)*
  - MIT License, Code of Conduct, Security policy, issue/PR templates, ADR conventions, canonical `docs/` structure, and `.gitignore` workspace hygiene.
- **M1 — Python Package, Configuration, CLI, CI, and Docker Foundation** *(Complete)*
  - `src/tracewise/` package with `uv` lockfile, `TracewiseConfig`, `tracewise init` and `tracewise doctor`, GitHub Actions CI, and optional non-root Playwright Docker runtime.
- **M2 — Target Safety and Read-Only Application Discovery** *(Complete)*
  - Strict URL, origin, redirect, and DNS/IP SSRF guardrails (with intentional local-dev support), deterministic local demo app, and read-only `tracewise scan` outputting a versioned `ApplicationModel`.
- **M3 — Deterministic Scenario Schema and Validation** *(Complete)*
  - Versioned `Scenario` contract with a strict 11-action allowlist, safety bounds, example scenarios, and `tracewise scenario validate|list|show`.
- **M4 — Playwright Browser Execution Engine** *(Complete)*
  - Isolated browser contexts per scenario, semantic-first locators, bounded async execution, timeouts, cancellation cleanup, approval gates for risky actions, and `tracewise test`.
- **M5 — Evidence, Deterministic Detectors, Findings, and Deduplication** *(Complete)*
  - Secret redaction, versioned evidence records, deterministic failure detectors separating environment errors from app defects, documented severity/confidence rules, and fingerprint deduplication.
- **M6 — SQLite History, Artifact Management, and Reports** *(Complete)*
  - Schema-versioned SQLite run history, artifact retention/pruning (`tracewise runs`), scenario replay (`tracewise replay`), and offline JSON, Markdown, and XSS-safe HTML reports (`tracewise report`).
- **M7 — Controlled k6 Performance Testing** *(Complete)*
  - Separate from Playwright: explicit endpoint allowlists, bounded workload templates, dry-run preview, mandatory approval gate, normalized metrics with local-generator disclaimers, and `tracewise load` (native or separate `grafana/k6` container without Docker socket mounting).
- **M8 — Hardening, Documentation, and First Non-AI Release** *(Complete)*
  - Adversarial security & fault-injection testing, clean-environment native and Docker Compose verification, complete user guides, and `0.1.0a1` pre-release candidate.

## Post-M8 Roadmap (M9–M14 Implemented)

- **M9–M11 — AI Security Contracts, Keyring Policy & Direct Provider Adapters** *(Complete)*
  - `ADR-0002`, fail-closed 4-OS keyring allowlist, Playwright/`k6` subprocess env scrubbing, SQLite `v3` (`llm_requests`, `ai_plans`), pinned capability registry, and direct stateless adapters for OpenAI (`store=False`), Anthropic (`output_config`), and Google Gemini (`generate_content`).
- **M12–M14 — Minimized Planner, Pricing/Budget Guards & Evaluation** *(Complete)*
  - `SanitizedAppModel` PII/secret scrubbing, zero-network `--preview`, `--consent-send-data` gate, deterministic risk/quarantine validation, versioned USD pricing catalog & budget circuit breakers, `tracewise ai {auth,providers,plan,plans,usage}`, and offline planner evaluation.
- **Future Extensions (Beyond M14):**
  - AI-assisted finding explanation & Playwright test-code export, static OpenAPI/AST route ingestion, native mobile adapter evaluation (e.g., Maestro), and historical multi-run analytics.
