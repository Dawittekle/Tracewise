# Troubleshooting Guide

## Playwright Browser Missing (`tracewise doctor` warns)

**Symptom:** `Playwright Python package is installed` or `Executable doesn't exist` when running `scan` or `test`.

**Fix:**
- Native: `uv run playwright install chromium` (and `uv run playwright install-deps chromium` on Linux if OS libraries are missing).
- Docker: use `docker compose run --rm tracewise ...` (Chromium is pre-installed in the image).

## Chromium Crashes Inside Docker (`Target closed` / `/dev/shm`)

**Symptom:** Browser tabs crash under concurrent workers in Linux containers.

**Fix:** Increase shared memory in `compose.yaml` via `TRACEWISE_SHM_SIZE`:

```bash
TRACEWISE_SHM_SIZE=4gb docker compose run --rm tracewise test ...
```

## Container Cannot Reach Host Application on Linux

**Symptom:** `ERR_CONNECTION_REFUSED` when targeting `http://localhost:3000` from inside Docker.

**Fix:** From inside a container, `localhost` refers to the container itself. Use `http://host.docker.internal:3000` with `--allow-private-networks` (`compose.yaml` configures `host-gateway` automatically).

## Target Blocked by Safety Policy (`TargetPolicyError`)

- **RFC1918 / Compose service names:** Pass `--allow-private-networks` (e.g., `http://demo-app:8000`).
- **Remote public targets:** Pass `--confirm-authorized`.
- **Cloud metadata (`169.254.169.254`) or `file://` / `javascript:`:** Always blocked by design.

## `k6` Not Found

`k6` is optional. Use `tracewise load --dry-run` to generate `script.js` and run the pinned `grafana/k6` Compose service (`profiles: ["perf"]`), or install `k6` natively.

## SQLite Schema Version Error (`StorageError`)

If `history.sqlite` was created by a newer Tracewise version, upgrade Tracewise or point `--workspace` to a new workspace directory.
