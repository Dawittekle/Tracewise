# Configuration Specification (`version: 1`)

Tracewise stores local configuration in `.tracewise/config.yaml` (or a custom workspace via `--workspace` or `TRACEWISE_WORKSPACE`).

## Precedence

Configuration values are resolved in this strict order (highest priority first):

1. **CLI flags** (command-specific options)
2. **`TRACEWISE_*` environment variables**
3. **YAML configuration file** (`.tracewise/config.yaml` or `--config`)
4. **Built-in safe defaults**

## Secrets Rule

**Never place API keys, passwords, cookies, or tokens in `config.yaml`.** The configuration loader rejects secret-like keys (`api_key`, `password`, `secret`, `token`, `authorization`) and embedded URL credentials (`http://user:pass@host`).

## Schema Reference (`version: 1`)

```yaml
version: 1

project:
  name: sample-web-app
  description: ""

target:
  base_url: null
  allowed_origins: []
  environment: local            # local | staging | custom
  allow_private_networks: false

discovery:
  max_routes: 30                # 1..200
  max_depth: 4                  # 1..10
  max_navigations: 50           # 1..300
  same_origin_only: true
  request_timeout_ms: 15000     # 1000..60000

execution:
  browser: chromium             # chromium
  headless: true
  workers: 1                    # 1..8 (hard ceiling: 8; no auto-scaling)
  max_scenarios: 10             # 1..20
  max_actions_per_scenario: 30  # 1..50
  action_timeout_ms: 15000      # 1000..60000
  scenario_timeout_seconds: 180 # 5..600

performance:
  enabled: false
  default_vus: 5                # 1..50
  max_vus: 50                   # 1..50
  max_duration_seconds: 60      # 1..60
  require_confirmation: true

report:
  formats: [html, json, markdown]
  include_screenshots: true
  include_traces: true
  retention_runs: 20            # 1..200
```

## Supported Environment Variables

- `TRACEWISE_WORKSPACE`
- `TRACEWISE_TARGET_BASE_URL`
- `TRACEWISE_TARGET_ENVIRONMENT`
- `TRACEWISE_TARGET_ALLOW_PRIVATE_NETWORKS`
- `TRACEWISE_DISCOVERY_MAX_ROUTES`
- `TRACEWISE_DISCOVERY_MAX_DEPTH`
- `TRACEWISE_EXECUTION_HEADLESS`
- `TRACEWISE_EXECUTION_WORKERS`
- `TRACEWISE_EXECUTION_MAX_SCENARIOS`
- `TRACEWISE_EXECUTION_ACTION_TIMEOUT_MS`
- `TRACEWISE_EXECUTION_SCENARIO_TIMEOUT_SECONDS`
- `TRACEWISE_REPORT_INCLUDE_TRACES`
- `TRACEWISE_REPORT_RETENTION_RUNS`
