# Quickstart Guide

This walkthrough runs the complete deterministic Tracewise workflow against the included local demo web application without any API key.

## 1. Initialize Workspace and Check Environment

```bash
uv run tracewise init --url http://127.0.0.1:8000 --name demo-store
uv run tracewise doctor
```

## 2. Start the Local Demo Application

In a separate terminal:

```bash
python3 examples/demo-app/server.py --host 127.0.0.1 --port 8000
```

## 3. Discover Routes (`scan`)

```bash
uv run tracewise scan --url http://127.0.0.1:8000
```

This creates `.tracewise/app_model.json` (`schema_version: 1`) in strict read-only mode without submitting forms.

## 4. Validate and Execute Scenarios (`scenario`, `test`)

Validate the example scenarios offline:

```bash
uv run tracewise scenario validate examples/scenarios
```

Execute low-risk scenarios (`SC-001` and `SC-003`), or include medium-risk form/login scenarios with explicit approval (`--approve-risky`):

```bash
uv run tracewise test --url http://127.0.0.1:8000 --scenarios examples/scenarios --approve-risky
```

## 5. Inspect History and Offline Reports (`runs`, `report`, `replay`)

```bash
uv run tracewise runs list
uv run tracewise runs latest
uv run tracewise report --latest --format all
uv run tracewise replay SC-001
```

Reports (`report.html`, `report.json`, `findings.json`, `report.md`) are written under `.tracewise/runs/<run_id>/`.

## 6. Preview Controlled API Load Testing (`load`)

```bash
uv run tracewise load --profile examples/perf-profiles/demo-smoke.yaml --dry-run
```

To execute with local `k6` installed, pass `--approve-load --confirm-target http://127.0.0.1:8000`. See [Performance Testing Guide](performance-testing.md) and [Docker Guide](docker.md) for container workflows.
