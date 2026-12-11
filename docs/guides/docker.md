# Docker Guide

Docker is an official **optional** execution mode for Tracewise. Native Python installation via `uv` remains fully supported.

## Prerequisites

- Docker Engine and Docker Compose v2 (`docker compose version`).
- No LLM API key is required.

## Quick Start (One-Shot CLI)

Build the image from the repository root:

```bash
docker compose build tracewise
```

Run one-shot CLI commands:

```bash
docker compose run --rm tracewise --help
docker compose run --rm tracewise --version
docker compose run --rm tracewise doctor --json
docker compose run --rm tracewise init --url http://host.docker.internal:3000
```

## Persistence (`/data` Volume)

Inside the container, `TRACEWISE_WORKSPACE` defaults to `/data`.

- By default, `compose.yaml` mounts the named volume `tracewise_data:/data` so `.tracewise/config.yaml`, SQLite history (`/data/database/history.sqlite`), and run artifacts (`/data/runs/<run_id>/`) persist across container runs without host UID/GID permission conflicts.
- After running `tracewise test` in one container, you can inspect history in a new container (`docker compose run --rm tracewise runs latest`) because all artifact paths in SQLite are stored relative to `/data`.
- If you prefer a host bind mount (`./.tracewise:/data`), ensure the host directory is writable by the container's `pwuser` UID/GID (or pass `--user "$(id -u):$(id -g)"` with `TRACEWISE_WORKSPACE=/data`).

## Shared Memory Configuration (`shm_size`)

Chromium uses `/dev/shm` heavily for renderer IPC. Docker's default 64 MB `/dev/shm` can cause browser tabs to crash under load.

`compose.yaml` makes shared memory configurable via `TRACEWISE_SHM_SIZE` (default `2gb`):

```bash
TRACEWISE_SHM_SIZE=4gb docker compose run --rm tracewise doctor
```

For raw `docker run` commands, pass `--init` and `--shm-size=2g` (or `--ipc=host` only when host IPC sharing is acceptable for your environment):

```bash
docker run --rm --init --shm-size=2g tracewise:local doctor
```

## Target Connectivity

- **Target running on your host machine:** Use `http://host.docker.internal:<port>`. `compose.yaml` includes `host.docker.internal:host-gateway` so this works on Linux as well as Docker Desktop.
- **Target running in the same Compose network:** Start the included demo app and scan it using its Compose service name (`demo-app`):

```bash
docker compose up -d demo-app
docker compose run --rm tracewise scan --url http://demo-app:8000 --allow-private-networks
docker compose run --rm tracewise test --url http://demo-app:8000 --scenarios /app/examples/scenarios/SC-001-browse-product.json --allow-private-networks
docker compose down
```

- **Remote authorized target:** Use the target's `https://` URL with `--confirm-authorized` and the same target-policy safeguards as native execution.

Avoid `network_mode: host` as a default; an explicit bridge network (`tracewise_net`) keeps container networking minimal.

## Security Design & Limitations

- **Pinned runtime:** `Dockerfile` pins `mcr.microsoft.com/playwright/python:v1.58.0-noble` to match `playwright==1.58.0` in `pyproject.toml`/`uv.lock`.
- **Non-root execution:** The container runs as `pwuser` (never `root` by default).
- **Init process:** `tini` (`ENTRYPOINT ["tini", "--", "tracewise"]`) and Compose `init: true` reap orphaned browser child processes.
- **Capabilities & seccomp:** Unconditional `cap_drop: [ALL]` is intentionally **not** applied because Chromium's sandbox and container startup may require specific capabilities or a custom Playwright seccomp profile depending on your Linux kernel/runtime. Never run Tracewise with `--privileged` or mount `/var/run/docker.sock`.
- **Build context isolation:** `.dockerignore` excludes `mydocs/`, `.git/`, `.env*`, `.tracewise/`, and local SQLite databases so private files are never baked into the image.
- **Boundary reminder:** Containerization reduces host exposure, but Docker is **not** a complete security boundary against hostile websites. Only run Tracewise against applications you are authorized to test.

