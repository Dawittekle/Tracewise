export const HERO_HIGHLIGHTS = [
  "Read-only discovery",
  "Optional BYOK AI",
  "Isolated Playwright",
  "Offline HTML reports",
] as const;

export const DEMO_FINDINGS_ROWS = [
  {
    id: "SC-001",
    route: "/products",
    kind: "Playwright",
    status: "Passed",
    statusKind: "pass",
    detail: "Catalog grid & detail pages verified (312 ms)",
  },
  {
    id: "SC-002",
    route: "/feedback",
    kind: "Medium · Approved",
    status: "Passed",
    statusKind: "pass",
    detail: "Form validation & confirmation state verified",
  },
  {
    id: "SC-003",
    route: "/broken",
    kind: "Confirmed Finding",
    status: "Failed",
    statusKind: "fail",
    detail: "Uncaught pageerror + GET /api/broken HTTP 500",
  },
  {
    id: "SC-004",
    route: "/login",
    kind: "Evidence Redaction",
    status: "Passed",
    statusKind: "pass",
    detail: "Password & Bearer token scrubbed -> [REDACTED]",
  },
] as const;

export const DEMO_CLI_OUTPUT = `$ uv run tracewise scan --url http://127.0.0.1:8000
Mapped 8 routes, 3 endpoints -> .tracewise/app_model.json

$ uv run tracewise ai plan --provider openai --preview
Host: https://api.openai.com (store=False) | Secrets & form values stripped

$ uv run tracewise test --scenarios examples/scenarios --approve-risky
PASS SC-001 /products   PASS SC-002 /feedback
FAIL SC-003 /broken     Confirmed Finding: pageerror + HTTP 500
PASS SC-004 /login      Credentials redacted cleanly`;

export const PILLARS = [
  {
    step: "01",
    title: "Read-only discovery",
    text: "Inspects same-origin routes, links, forms, and passive endpoints into ApplicationModel without mutating app state.",
  },
  {
    step: "02",
    title: "Optional BYOK planning",
    text: "Minimizes metadata into SanitizedAppModel, previews outbound payloads offline, and proposes draft scenarios.",
  },
  {
    step: "03",
    title: "Deterministic execution",
    text: "Validates every step against an 11-action allowlist and runs scenarios inside isolated Playwright workers.",
  },
  {
    step: "04",
    title: "Evidence & offline reports",
    text: "Saves SQLite v3 run history, SHA-256 artifacts, optional Grafana k6 load runs, and standalone HTML/JSON/MD.",
  },
] as const;

export const QUICKSTART_MODES = [
  {
    id: "native",
    label: "Native (uv)",
    command: `git clone https://github.com/Dawittekle/Tracewise.git && cd Tracewise
uv sync && uv run playwright install chromium
python3 examples/demo-app/server.py --host 127.0.0.1 --port 8000

# In another terminal: scan, run scenarios, and generate offline report
uv run tracewise scan --url http://127.0.0.1:8000
uv run tracewise test --url http://127.0.0.1:8000 --scenarios examples/scenarios --approve-risky
uv run tracewise report --latest --format all`,
    copyLine: "uv sync && uv run playwright install chromium && uv run tracewise scan --url http://127.0.0.1:8000",
  },
  {
    id: "byok",
    label: "Optional BYOK AI",
    command: `uv sync --extra ai-openai --extra ai-keyring
uv run tracewise ai auth add openai
uv run tracewise ai plan --provider openai --preview
uv run tracewise ai plan --provider openai --goal "Verify login & catalog" --consent-send-data
uv run tracewise ai plans accept <plan_id>
uv run tracewise test --url http://127.0.0.1:8000 --approve-risky`,
    copyLine: "uv sync --extra ai-openai --extra ai-keyring && uv run tracewise ai plan --provider openai --preview",
  },
  {
    id: "docker",
    label: "Docker Compose",
    command: `docker compose build tracewise
docker compose up -d demo-app
docker compose run --rm tracewise scan --url http://demo-app:8000 --allow-private-networks
docker compose run --rm tracewise test --url http://demo-app:8000 --allow-private-networks --approve-risky`,
    copyLine: "docker compose build tracewise && docker compose run --rm tracewise doctor",
  },
] as const;

export const SAFETY_BULLETS = [
  {
    label: "Direct BYOK TLS only",
    text: "Calls go straight to OpenAI (store=False), Anthropic, or Gemini—zero Tracewise servers or telemetry.",
  },
  {
    label: "4-OS keyring allowlist",
    text: "Persists keys only in macOS Keychain, SecretService, KWallet, or Windows Credential Locker.",
  },
  {
    label: "Subprocess scrubbing",
    text: "Playwright Chromium and Grafana k6 child processes never inherit provider API keys.",
  },
  {
    label: "Humans approve execution",
    text: "AI proposals remain drafts; risky steps and load tests require explicit CLI approval.",
  },
] as const;

export const FAQ_LIST = [
  {
    q: "Does Tracewise require an LLM or API key?",
    a: "No. Application discovery, scenario validation, Playwright execution, SQLite history, offline reports, and Grafana k6 load testing all run with zero API keys and zero optional AI extras.",
  },
  {
    q: "Does application data leave my machine?",
    a: "Only when you explicitly run tracewise ai plan with consent (--consent-send-data or TTY confirm). Outbound requests send a PII-scrubbed SanitizedAppModel—never cookies, auth headers, form values, screenshots, or traces.",
  },
  {
    q: "Where are API keys stored?",
    a: "In standard provider environment variables (OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY) or an approved OS keychain. Keys are never stored in config.yaml, SQLite, or reports.",
  },
  {
    q: "Does Tracewise replace Playwright tests?",
    a: "No. It complements existing Playwright and unit tests by discovering untested user journeys and reproducing failures with evidence.",
  },
  {
    q: "Which providers and runtimes are supported?",
    a: "Python 3.12+ (macOS, Linux, Windows) and Docker Compose (non-root pwuser), with optional BYOK support for OpenAI, Anthropic, and Google Gemini.",
  },
  {
    q: "What is planned after v0.1?",
    a: "Under consideration: AI-assisted finding explanations, standalone Playwright test export, static OpenAPI discovery, and historical run analytics.",
  },
] as const;
