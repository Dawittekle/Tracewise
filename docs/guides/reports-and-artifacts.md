# Reports and Artifacts Guide

Tracewise generates offline-readable reports in three formats:
- `report.html` — self-contained HTML (zero external CDNs, strict Jinja2 auto-escaping, Content-Security-Policy meta tag).
- `report.json` & `findings.json` — machine-readable versioned JSON (`schema_version: 1`).
- `report.md` — Markdown summary safe for issue trackers and PR comments.

## Generate Reports

Reports are automatically written to `.tracewise/runs/<run_id>/` at the end of `tracewise test`, and can be regenerated offline anytime from SQLite history:

```bash
tracewise report --latest --format all
tracewise report --run <run_id> --format html --output ./exported-report
```

## Artifact Retention

Manage disk usage with:

```bash
tracewise runs prune --keep 20 --yes
```
