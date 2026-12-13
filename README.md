![Tracewise](https://raw.githubusercontent.com/Dawittekle/Tracewise/main/docs/brand/png/tracewise-lockup-horizontal.png)

**Find the bugs your test suite doesn't know to look for.**

Tracewise is an open-source, local-first web application testing CLI. It is designed to discover application workflows, execute controlled browser scenarios, collect reproducible evidence, and generate prioritized offline reports—with optional Grafana k6 API load testing.

## Development Approach: Deterministic Core First

Tracewise is being built in two clear stages:

1. **Pre-LLM Foundation (Current Focus, M0–M8):** Read-only application discovery, strict target safety, manually authored versioned scenarios, isolated Playwright execution, deterministic failure detection, secret redaction, SQLite run history, offline HTML/JSON/Markdown reports, and controlled k6 performance tests. **Works completely without an LLM API key.**
2. **AI-Assisted Exploration (Post-M8):** BYOK LLM scenario planning, behavioral user profiles, token/cost tracking, and AI-assisted explanation built on top of the validated deterministic engine.

## Architecture Overview

```mermaid
flowchart TD
    A["Web Application"] --> B["Read-Only Discovery (Playwright)"]
    B --> C["Versioned ApplicationModel"]
    C --> D["Validated Scenarios (Manual / Post-M8 AI)"]
    D --> E["Bounded Execution Orchestrator"]
    E --> F["Playwright Browser Workers"]
    E --> G["k6 API Load Runner (Explicit Approval)"]
    F --> H["Redacted Evidence & Deterministic Detectors"]
    G --> H
    H --> I["SQLite History & Offline Reports (HTML / JSON / MD)"]
```

## Planned Technology Stack

| Component | Technology |
|---|---|
| Language & Packaging | Python (`>=3.12`) · `uv` |
| CLI & Validation | Typer · Pydantic |
| Browser Automation | Playwright for Python |
| Load Testing | Grafana k6 (optional, separate engine) |
| Storage | SQLite |
| Reports | HTML (Jinja2) · JSON · Markdown |
| Optional Containers | Docker & Docker Compose |

## Project Status

`0.1.0a1` — Pre-LLM deterministic foundation (**M0–M8**) implemented. Tracewise runs end-to-end locally or via Docker without an LLM API key. See [docs/roadmap.md](docs/roadmap.md) for post-M8 AI plans.

## Documentation

- **[Quickstart Guide](docs/guides/quickstart.md)** — Run `init`, `doctor`, `scan`, `test`, `report`, and `load --dry-run` against the demo app.
- **[Installation Guide](docs/guides/installation.md)** — Native Python (`uv` / `pip`) and optional Docker setup.
- **[Docker Guide](docs/guides/docker.md)** — Containerized CLI, Compose demo workflow, volumes, and security notes.
- **[Documentation Index](docs/README.md)** — All guides, specifications, and architecture decision records.
- **[Project Guide](docs/PROJECT_GUIDE.md)** — Full product vision, technical architecture, and quality standards.

## Contributing

Contributions are welcome! Please read the **[Contributing Guide](docs/CONTRIBUTING.md)** before opening an issue or pull request.

For security vulnerabilities, please follow **[SECURITY.md](SECURITY.md)** instead of opening a public issue.

## License

Released under the [MIT License](LICENSE).
