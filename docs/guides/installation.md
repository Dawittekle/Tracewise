# Installation Guide

Tracewise supports **native Python installation** (recommended for most developers) and an **optional Docker runtime**. Neither mode requires an LLM API key.

## Prerequisites

- **Python:** `3.12` or `3.13`
- **`uv`** (recommended) or `pip`
- **Optional:** Grafana `k6` (only needed for native `tracewise load` execution)

## Native Installation (From Source / Development)

```bash
git clone https://github.com/Dawittekle/Tracewise.git
cd Tracewise

uv sync --all-groups
uv run playwright install chromium
uv run tracewise doctor
```

If you are installing the built package into a separate environment:

```bash
pip install tracewise
playwright install chromium
tracewise doctor
```

## Optional Docker Installation

If you prefer not to install Chromium on your host machine, use the [Docker Guide](docker.md):

```bash
docker compose build tracewise
docker compose run --rm tracewise doctor --json
```
