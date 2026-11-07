## Summary

<!-- Describe what this pull request changes and why. -->

Related issue: #

## Scope & Non-Goals

- **In scope:**
- **Out of scope:**

## Type of Change

- [ ] Bug fix
- [ ] New feature
- [ ] Documentation update
- [ ] Tests / CI / Docker
- [ ] Refactor

## Verification

<!-- List the exact commands you ran and their results. Do not check boxes for checks you did not run. -->

- [ ] `uv run pytest`
- [ ] `uv run ruff check .`
- [ ] `uv run ruff format --check .`
- [ ] Type checks / Docker checks (if applicable)

## Contributor Checklist

- [ ] Read [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md) and kept this PR focused on one coherent change.
- [ ] Added or updated unit/integration tests for changed behavior (no paid LLM API key required).
- [ ] Updated documentation and examples where public CLI, config, or schemas changed.
- [ ] Justified any new dependencies and verified license compatibility.
- [ ] Confirmed no secrets, credentials, `.tracewise/` artifacts, or private `mydocs/` files are included.
- [ ] Verified safety controls (origin/URL checks, redaction, HTML escaping, approval gates) were not weakened.
