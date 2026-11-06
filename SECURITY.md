# Security Policy

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues, discussions, or pull requests.**

If you discover a security vulnerability in Tracewise (for example: SSRF/target-policy bypasses, arbitrary code execution from scenario files, HTML report XSS, secret-redaction leaks, or Docker privilege/mount issues), report it privately using either of these channels:

1. **GitHub Private Vulnerability Reporting:** [Open a private security advisory](https://github.com/Dawittekle/Tracewise/security/advisories/new) on the Tracewise repository.
2. **Direct Email:** Send details to **linksdawa@gmail.com** with `[SECURITY] Tracewise:` in the subject line.

Please include:
- A clear description of the vulnerability and potential impact.
- Minimal reproduction steps, sample scenario/config, or proof-of-concept.
- Environment details (OS, Python version, Native vs Docker execution).

Maintainers aim to acknowledge reports within 72 hours and coordinate a fix before any public disclosure.

## Supported Versions

Tracewise is currently in pre-release development (`0.x`). Security fixes will be applied to the `main` branch and included in the next release once `0.1.0` is published.

## Responsible Testing & Scope Reminders

- **Authorized targets only:** Only run Tracewise against applications you own or have explicit permission to test.
- **Data handling:** Local reports, screenshots, and Playwright traces may capture sensitive information rendered by the target application. Never commit `.tracewise/` artifacts, credentials, or private `mydocs/` files.
- **Container boundary:** Docker execution provides process and filesystem isolation conveniences, not a complete sandbox against hostile websites.
