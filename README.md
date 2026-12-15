![Tracewise — Find the bugs your test suite doesn't know to look for.](https://raw.githubusercontent.com/Dawittekle/Tracewise/main/docs/brand/png/tracewise-readme-hero.gif)

[![CI](https://github.com/Dawittekle/Tracewise/actions/workflows/ci.yml/badge.svg)](https://github.com/Dawittekle/Tracewise/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%20%7C%203.13-11161B?labelColor=11161B&color=B7F36B)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-11161B?labelColor=11161B&color=A7B0B8)](LICENSE)
[![Discussions](https://img.shields.io/github/discussions/Dawittekle/Tracewise?label=discussions&labelColor=11161B&color=20272D)](https://github.com/Dawittekle/Tracewise/discussions)

**Find the bugs your test suite doesn't know to look for.**

Tracewise is an open-source, local-first web application testing CLI. It discovers routes in strict read-only mode, runs validated Playwright scenarios in isolated browser contexts, captures redacted evidence, stores run history locally in SQLite, and generates self-contained offline reports—with optional Grafana k6 API load testing.

---

## Key Capabilities

- **Read-Only Application Discovery (`scan`)** — Crawls reachable same-origin routes and passive XHR/fetch endpoints without submitting forms or mutating state.
- **Deterministic Browser Execution (`test`, `replay`)** — Runs versioned YAML/JSON scenarios in isolated Playwright `BrowserContext` workers with bounded concurrency and guaranteed cleanup.
- **Evidence-Backed Findings** — Separates confirmed defects, suspected issues, recommendations, and environment errors using fingerprint deduplication and SHA-256 artifacts.
- **Self-Contained Offline Reports (`report`)** — Generates XSS-safe HTML (with embedded IBM Plex typography, light/dark/print themes), JSON, and Markdown reports with zero external network dependencies.
- **Controlled API Load Testing (`load`)** — Generates bounded Grafana k6 scripts with `--dry-run` previews and explicit `--approve-load` confirmation.
- **Optional BYOK AI Planning (`ai`)** — Proposes schema-validated draft scenarios from a minimized `ApplicationModel` with zero-network `--preview`, explicit consent, and local USD cost tracking (optional extras; zero SDKs required by default).
- **Local-First & Container-Ready** — Works natively via `uv` / `pip` or inside a pinned non-root Docker Compose setup.

---

## Quickstart

### 1. Install and verify

```bash
git clone https://github.com/Dawittekle/Tracewise.git
cd Tracewise
uv sync
uv run playwright install chromium
```

### 2. Run against the included demo app

Start the built-in zero-dependency demo app in one terminal:

```bash
python3 examples/demo-app/server.py --host 127.0.0.1 --port 8000
```

Then run the full workflow in a second terminal:

```bash
uv run tracewise init --url http://127.0.0.1:8000 --name demo-store
uv run tracewise doctor
uv run tracewise scan --url http://127.0.0.1:8000
uv run tracewise test --url http://127.0.0.1:8000 --scenarios examples/scenarios --approve-risky
uv run tracewise runs list
```

Open the generated `.tracewise/runs/<run_id>/report.html` in any browser—no internet connection or external assets required.

---

## CLI Commands

| Command | Purpose |
|---|---|
| `tracewise init` | Create `.tracewise/config.yaml` without touching the target app |
| `tracewise doctor` | Check Python, workspace, Playwright, k6, and container `/dev/shm` health |
| `tracewise scan` | Discover routes and passive endpoints in strict read-only mode |
| `tracewise scenario` | `validate`, `list`, and `show` deterministic scenario files |
| `tracewise test` | Execute scenarios in isolated Playwright contexts and emit reports |
| `tracewise replay` | Re-validate and re-run a recorded run or scenario |
| `tracewise report` | Render offline HTML, JSON, and Markdown reports from SQLite history |
| `tracewise runs` | `list`, `show`, `latest`, and `prune` saved runs and artifacts |
| `tracewise load` | Preview (`--dry-run`) or execute explicitly approved k6 API load profiles |

Every inspection/execution command supports `--json` for clean machine-readable stdout and `--no-color` / `NO_COLOR` for plain terminal output.

---

## Architecture

```mermaid
flowchart LR
    App["Target Web App"] --> Scan["Read-Only Discovery (Playwright)"]
    Scan --> Model["ApplicationModel"]
    Model --> Scenarios["Validated Scenarios"]
    Scenarios --> Runner["Bounded Orchestrator"]
    Runner --> Workers["Isolated Browser Workers"]
    Runner --> K6["Approved k6 Runner"]
    Workers --> Analysis["Redacted Evidence & Detectors"]
    K6 --> Analysis
    Analysis --> Output["SQLite History & Offline Reports"]
```

---

## Safety by Default

- **Target & SSRF Guardrails:** Enforces URL scheme checks, same-origin allowlists, redirect validation, and DNS/IP blocking (local loopback allowed for dev; private/remote targets require explicit opt-in flags).
- **Explicit Approval Gates:** Medium/high-risk scenario steps require `--approve-risky`; load tests require `--approve-load --confirm-target <origin>`.
- **Automatic Redaction:** Strips credentials, authorization headers, cookies, tokens, and password-field values from logs, SQLite records, and reports.

---

## Documentation & Community

| Resource | Description |
|---|---|
| [Quickstart Guide](docs/guides/quickstart.md) | End-to-end local walkthrough |
| [Installation](docs/guides/installation.md) & [Docker Guide](docs/guides/docker.md) | Native `uv`/`pip` and non-root Docker Compose setups |
| [Writing Scenarios](docs/guides/writing-scenarios.md) | Authoring and validating test scenarios |
| [AI Scenario Planning](docs/guides/ai-planning.md) | Optional BYOK setup, `--preview`, consent gates, and usage ledger |
| [Architecture & Specs](docs/README.md) | Module boundaries, security model, and versioned schemas |
| [Roadmap](docs/roadmap.md) | Milestone history and planned future capabilities |
| [Contributing](docs/CONTRIBUTING.md) | Development setup, tests, and PR guidelines |
| [Discussions](https://github.com/Dawittekle/Tracewise/discussions) | Questions, ideas, and community show-and-tell |
| [Security Policy](SECURITY.md) | Private vulnerability reporting |

---

Released under the [MIT License](LICENSE).
