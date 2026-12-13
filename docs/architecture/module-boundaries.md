# Module Boundaries

Tracewise enforces strict one-way dependencies so core data contracts remain portable and testable without browser or CLI runtimes.

## Dependency Rules

- **`tracewise.core`** (`errors`, `logging`, `target_policy`, `application_model`, `scenario`, `execution`, `evidence`, `finding`, `performance`):
  - Depends only on the Python standard library and Pydantic.
  - **Must never** import `playwright`, `typer`, `jinja2`, `sqlite3`, or `subprocess`.
  - Enforced automatically by `tests/unit/test_architecture_boundaries.py`.
- **Adapters (`browser`, `discovery`, `performance`, `storage`, `reporting`):**
  - Translate external tool data (Playwright DOM/events, k6 JSON summaries, SQLite rows, Jinja2 templates) into `tracewise.core` models.
- **Separation of Engines:**
  - `browser` / `discovery` never import `performance`.
  - `performance` never imports `playwright` or `browser`.
- **No Premature LLM Modules:**
  - `llm/` and `intelligence/` modules do not exist in M0–M8; AI planning will be layered on top of `Scenario` and `ApplicationModel` contracts only after M8.
