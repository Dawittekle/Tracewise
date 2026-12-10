# Performance Testing Guide (Grafana k6)

Tracewise separates API performance testing from Playwright browser execution.

## 1. Preview Safely (`--dry-run`)

Always inspect the target origin, allowlisted endpoints, VUs, and duration before running:

```bash
tracewise load --profile examples/perf-profiles/demo-smoke.yaml --dry-run
```

## 2. Native Execution (Requires Local `k6`)

```bash
tracewise load \
  --profile examples/perf-profiles/demo-smoke.yaml \
  --approve-load \
  --confirm-target http://127.0.0.1:8000
```

## 3. Docker Execution (No Docker Socket Required)

In Docker mode, Tracewise never mounts `/var/run/docker.sock`. Instead, generate the validated `script.js` with `tracewise`, run the pinned `grafana/k6` Compose service (`profiles: ["perf"]`), and import the resulting `summary.json`:

```bash
docker compose up -d demo-app
docker compose run --rm tracewise load \
  --profile /app/examples/perf-profiles/demo-smoke.yaml \
  --url http://demo-app:8000 \
  --allow-private-networks \
  --dry-run
```

Run `k6` on the same `tracewise_net` network against `/data/performance/<perf_id>/script.js` and import the summary with `tracewise load --import-summary ...`.

## Limitations

Observed throughput and latency are bounded by the local machine or container running k6. Results do not prove maximum capacity of a production target.
