# Contributing to Tracewise

Thank you for your interest in contributing to Tracewise. This guide explains how to understand the project, prepare a development environment, choose a contribution, run checks, and submit a focused pull request.

Tracewise is an open-source, local-first web application testing CLI. Its first development phase focuses on deterministic application discovery, manually defined scenarios, controlled browser execution, evidence collection, and reporting. LLM-powered planning is a later capability; contributors should not make the core test suite depend on a paid model API.

> **Start here:** Read the [Project Guide](PROJECT_GUIDE.md) and [Roadmap](roadmap.md) before proposing a substantial architectural change.

---

## 1. Ways to contribute

Contributions are welcome in several areas:

- Bug reports and reproducible examples.
- Documentation improvements and typo fixes.
- Unit and integration tests.
- CLI usability and error messages.
- Target validation and application discovery.
- Scenario schemas and validation.
- Playwright action handlers and execution reliability.
- Evidence collection and finding classification.
- SQLite storage and report generation.
- Docker workflows and documentation.
- k6 performance-profile validation and result parsing.
- Security and privacy improvements.

For a first contribution, documentation, tests, small bug fixes, and focused CLI improvements are excellent places to begin.

## 2. Before starting work

1. Read the README and the relevant sections of the Project Guide.
2. Search existing issues and pull requests to avoid duplicating work.
3. For a small, clearly scoped bug or documentation correction, you can open a PR directly.
4. For a new feature, public schema change, new dependency, or architectural change, open an issue or discussion first.
5. Wait for maintainers to agree on the direction before doing substantial work.

Please do not spend time implementing a large feature until the project direction and expected behavior have been discussed.

## 3. Development prerequisites

The repository's `pyproject.toml` is the source of truth for supported Python versions and dependency requirements. The project uses:

- Python.
- `uv` for environment and dependency management.
- Git.
- Docker Engine and Docker Compose for container-related work.
- Playwright browser dependencies for browser execution.
- Grafana k6 for performance-engine work.

An LLM API key is not required for the deterministic core, unit tests, or ordinary contribution workflow.

If a required tool is unavailable, explain what is missing in your PR rather than silently skipping the corresponding checks.

## 4. Set up the development environment

The following commands describe the intended development workflow. Keep this guide synchronized with the actual package configuration as the CLI evolves.

```bash
# Clone the repository
git clone https://github.com/Dawittekle/Tracewise.git
cd Tracewise

# Install the project and development dependencies
uv sync --all-groups

# Install the browser used by the Playwright test suite
uv run playwright install chromium

# Run the test suite
uv run pytest

# Run lint checks
uv run ruff check .

# Check formatting
uv run ruff format --check .

# Run the CLI
uv run tracewise --help
uv run tracewise doctor
```

If the default branch, package name, or command entry point changes, follow the current repository instructions and report stale documentation in an issue or PR.

### Docker development

Docker is an optional supported way to run Tracewise. Native development remains suitable for most Python contributions.

Once the Docker files are available, use the documented workflow in [Docker Guide](guides/docker.md). The intended smoke-test pattern is:

```bash
docker compose build tracewise
docker compose run --rm tracewise --help
```

Do not assume these services or commands exist before their milestone has been implemented. The Docker guide must document the current working commands.

## 5. Project organization

The public repository is organized by responsibility:

- `src/tracewise/` — installable application package.
- `tests/` — unit, integration, end-to-end, and fixture-based tests.
- `examples/` — demonstration application and sample scenarios.
- `docs/` — project guide, architecture, specifications, contribution guide, and user guides.
- `.github/` — issue templates, pull request template, and CI workflows.

The `mydocs/` directory is reserved for private maintainer plans and agent prompts. It is intentionally ignored by Git. **Never add private `mydocs/` contents to a pull request.**

## 6. Coding standards

- Add type hints to public functions and core interfaces.
- Keep modules focused and avoid unrelated responsibilities in one file.
- Prefer clear names and straightforward control flow.
- Use Pydantic to validate external configuration and versioned data contracts where appropriate.
- Keep core models independent of browser and performance adapters.
- Use explicit error types and actionable error messages.
- Do not silently swallow exceptions.
- Avoid global mutable state.
- Clean up browser, subprocess, database, and file resources on both success and failure.
- Add comments to explain important invariants or safety decisions, not obvious lines of code.
- Avoid unnecessary dependencies. Explain the need and alternatives when proposing one.
- Do not introduce LLM calls into deterministic core tests.

## 7. Testing expectations

Every behavior change should include appropriate tests.

### Unit tests

Use unit tests for:
- Data models and serialization.
- Configuration parsing.
- URL and origin validation.
- Scenario schema validation.
- Action parameter validation.
- Severity and confidence rules.
- Finding fingerprints and deduplication.
- Secret redaction.
- Report formatting and escaping.

### Integration tests

Use integration tests for:
- Playwright adapter behavior.
- Browser lifecycle and context isolation.
- SQLite persistence and migrations.
- Artifact management.
- HTML/JSON/Markdown report generation.
- k6 summary parsing.
- Docker build and CLI smoke tests.

### End-to-end tests

Use the local fixture application in `examples/` or `tests/fixtures/`. Tests must be repeatable and must not depend on arbitrary public websites.

### Safety and privacy tests

When a change touches target handling, browser execution, scenarios, or reports, consider tests for:
- Invalid schemes and origins.
- Redirects to disallowed destinations.
- Local/private network policy.
- Page/action/time limits.
- Unsafe scenario actions.
- Cancellation and cleanup.
- Secret redaction.
- HTML escaping of application-controlled text.

### Before submitting

Run the relevant checks:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Also run type checks, package build, browser integration tests, or Docker checks when relevant and configured in the repository. Do not claim a check passed unless you ran it.

## 8. Branch and commit conventions

Create a focused branch from the current default branch.

Suggested branch prefixes:

```text
feat/<short-description>
fix/<short-description>
docs/<short-description>
test/<short-description>
refactor/<short-description>
ci/<short-description>
chore/<short-description>
```

Use Conventional Commit-style messages:

```text
feat: add application route discovery
fix: close browser context after timeout
docs: explain local Docker workflow
test: cover invalid scenario targets
refactor: separate finding classification
ci: test supported Python versions
```

Keep commits small and coherent. Avoid combining unrelated features, refactors, and documentation changes in one PR.

## 9. Pull request expectations

A pull request should:

- Solve one clear problem.
- Link a related issue or design discussion where appropriate.
- Include tests for changed behavior.
- Update documentation and examples when needed.
- Explain new dependencies and why they are necessary.
- Describe public schema or CLI changes.
- Identify security, privacy, or performance implications.
- Include screenshots or sample report output when they help reviewers.
- Pass the required CI checks.

Use the repository's pull request template. Keep the title descriptive and the change reasonably small.

### PR checklist

- [ ] The change has a clear purpose and limited scope.
- [ ] Related issue or discussion is linked where appropriate.
- [ ] Tests were added or updated.
- [ ] Relevant tests pass locally.
- [ ] Ruff checks pass.
- [ ] Formatting checks pass.
- [ ] Documentation and examples are updated.
- [ ] New dependencies are justified.
- [ ] Public schemas and CLI behavior are documented.
- [ ] No secrets, personal data, or private `mydocs/` files are included.
- [ ] Generated databases, reports, traces, and browser profiles are not accidentally committed.
- [ ] Safety and privacy controls have not been weakened.

## 10. Security and responsible testing

Tracewise interacts with web applications. Only test systems you own or have explicit permission to test.

- Do not use Tracewise to perform unauthorized testing.
- Do not run load tests against third-party or production systems without explicit authorization and an approved workload.
- Do not add behavior that bypasses target restrictions, approval checks, or safety limits.
- Do not commit credentials, cookies, browser profiles, or private test data.
- Do not include real user data in fixtures or screenshots.
- Report suspected vulnerabilities privately using the process in [`SECURITY.md`](../SECURITY.md), rather than publishing exploit details in an ordinary issue.

A Docker container is not a guarantee that an untrusted target is safe. Changes to browsing, networking, or container permissions should be reviewed carefully.

## 11. Documentation contributions

Documentation is part of the product. When changing behavior, update the relevant guide or specification.

- Keep `README.md` focused on the public introduction and quick start.
- Keep the full project vision in `PROJECT_GUIDE.md`.
- Keep architectural explanations under `architecture/`.
- Keep stable data contracts under `specifications/`.
- Keep practical instructions under `guides/`.
- Keep public brand assets and identity guidelines under `brand/` ([Brand Asset Library](brand/README.md), [Brand Guide](brand/BRAND_GUIDE.md)). Do not modify brand colors, logo geometry, or typography without maintainer approval, and never store private notes in `docs/brand/`.
- Record important technical decisions under `decisions/`.
- Keep this contribution guide as the single canonical file at `docs/CONTRIBUTING.md`.

Prefer examples that can be run locally and do not require private keys or paid services.

## 12. Community expectations

Be respectful, constructive, and open to review feedback. Explain disagreements with technical reasoning. Reviewers may request changes to improve correctness, tests, security, documentation, or consistency with the roadmap.

Not every proposed feature will be accepted. Maintainers may close work that conflicts with project scope, creates unnecessary complexity, or lacks a clear use case.

Thank you for helping make Tracewise reliable, reproducible, and useful to developers.
