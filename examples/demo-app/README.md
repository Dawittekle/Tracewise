# Tracewise Demo Web Application

A zero-dependency, deterministic local web application for Tracewise discovery, browser scenario execution, evidence/redaction, and API load-testing examples.

## Run Natively

```bash
python3 examples/demo-app/server.py --host 127.0.0.1 --port 8000
```

## Routes

| Route | Purpose |
|---|---|
| `/` | Home page with navigation links |
| `/products`, `/products/1`, `/products/2` | Product catalog & detail pages |
| `/feedback` | Form with email, select, checkbox, and textarea validation |
| `/login` | Synthetic login form (`demo@example.test` / `demo-secret-123`) |
| `/broken` | Intentional unhandled JS `pageerror` + `/api/broken` HTTP `500` |
| `/xss-title` | Untrusted HTML/script title fixture for report-escaping tests |
| `/redirect-external` | HTTP `302` redirect to `https://example.invalid/` |
| `/api/health`, `/api/items`, `/api/slow` | JSON API endpoints for smoke/load testing |
