# Tracewise Documentation Index

Welcome to the Tracewise documentation. Tracewise is an open-source, local-first web application testing CLI focused first on deterministic discovery, scenario validation, controlled Playwright execution, evidence-backed findings, and offline reporting, with AI-assisted planning planned after the core foundation is complete.

## Core Documents

- **[Project Guide](PROJECT_GUIDE.md)** — Full product vision, core principles, technical architecture, safety requirements, and quality standards.
- **[Contributing Guide](CONTRIBUTING.md)** — Single canonical guide for setting up a development environment, coding standards, testing expectations, and pull requests.
- **[Public Roadmap](roadmap.md)** — Milestone roadmap covering the M0–M8 deterministic foundation and post-M8 AI capabilities.
- **[Brand Asset Library](brand/README.md)** — Canonical logos, color tokens, and usage rules ([Brand Guide](brand/BRAND_GUIDE.md)).
- **[Architecture Decision Records](decisions/README.md)** — Recorded engineering and governance decisions (starting with [ADR-0001](decisions/ADR-0001-pre-llm-foundation-and-tech-stack.md)).

## Architecture, Specifications, and Guides

- **Architecture (`docs/architecture/`):**
  - **[Architecture Overview](architecture/overview.md)** — Modular monolith data flow and engine separation.
  - **[Module Boundaries](architecture/module-boundaries.md)** — Dependency rules and `core` purity invariants.
  - **[Security Model](architecture/security-model.md)** — Target policy, origin/redirect checks, and SSRF/DNS protections.
  - **[AI Security Model](architecture/ai-security-model.md)** — BYOK key policy, prompt-injection containment, and approval invariants.
  - **[Provider Privacy](architecture/provider-privacy.md)** — Provider data retention, Gemini tier/Auth Key policy, and OS keyring boundaries.
  - **[Execution Lifecycle](architecture/execution-lifecycle.md)** — Playwright worker pool, timeouts, and cancellation cleanup.
- **Specifications (`docs/specifications/`):**
  - **[Configuration Specification](specifications/configuration.md)** — `.tracewise/config.yaml` schema (`version: 1`), bounds, and precedence.
  - **[ApplicationModel Specification](specifications/application-model.md)** — Versioned `ApplicationModel` contract (`schema_version: 1`).
  - **[Scenario Format Specification](specifications/scenario-format.md)** — Versioned `Scenario` contract (`schema_version: 1`) and 11-action allowlist.
  - **[Evidence Model Specification](specifications/evidence-model.md)** — Versioned `EvidenceRecord`, SHA-256 artifacts, and secret redaction rules.
  - **[Finding Model Specification](specifications/finding-model.md)** — Versioned `Finding` status, severity, confidence, and deduplication.
  - **[Performance Profile Specification](specifications/performance-profile.md)** — Versioned `LoadProfile` (`schema_version: 1`) and k6 bounds.
  - **[AI Plan Format Specification](specifications/ai-plan-format.md)** — Versioned `SanitizedAppModel` and `CandidatePlan` contracts.
  - **[AI Usage Model Specification](specifications/ai-usage-model.md)** — Versioned `LLMUsageRecord`, `PricingEntry`, and `CostStatus` contracts.
- **User Guides (`docs/guides/`):**
  - **[Installation Guide](guides/installation.md)** — Native Python (`uv` / `pip`) and optional Docker installation.
  - **[Quickstart Guide](guides/quickstart.md)** — End-to-end walkthrough against the local demo application.
  - **[Docker Guide](guides/docker.md)** — Optional Docker & Compose runtime, volumes, shared memory, and security notes.
  - **[Writing Scenarios](guides/writing-scenarios.md)** — Authoring and validating deterministic manual scenarios.
  - **[Reports & Artifacts](guides/reports-and-artifacts.md)** — Offline HTML, JSON, and Markdown reports and retention.
  - **[Performance Testing](guides/performance-testing.md)** — Controlled Grafana k6 smoke/load testing.
  - **[AI Scenario Planning](guides/ai-planning.md)** — Optional BYOK setup, `--preview`, consent gates, draft plans, and usage tracking.
  - **[Troubleshooting Guide](guides/troubleshooting.md)** — Common Playwright, Docker, target-policy, and SQLite solutions.
