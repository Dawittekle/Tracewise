# Pin Playwright base image to match `playwright==1.58.0` in pyproject.toml / uv.lock
FROM mcr.microsoft.com/playwright/python:v1.58.0-noble

# Install tini for clean PID 1 reaping of browser child processes
RUN apt-get update \
    && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/*

# Copy pinned uv binary
COPY --from=ghcr.io/astral-sh/uv:0.11.20 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/tracewise-venv \
    PATH="/opt/tracewise-venv/bin:$PATH" \
    TRACEWISE_WORKSPACE=/data

WORKDIR /app

# Install dependencies first for better layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Copy only public package source and metadata (.dockerignore excludes mydocs, .git, .env, .tracewise)
COPY README.md LICENSE ./
COPY src ./src
COPY examples/scenarios ./examples/scenarios
COPY examples/perf-profiles ./examples/perf-profiles
RUN uv sync --locked --no-dev --no-editable

# Prepare writable workspace mount point for non-root user
RUN mkdir -p /data /workspace && chown -R pwuser:pwuser /data /workspace

USER pwuser
WORKDIR /workspace

ENTRYPOINT ["tini", "--", "tracewise"]
CMD ["--help"]

