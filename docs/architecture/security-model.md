# Security Model

Tracewise visits running web applications and executes automated actions. Target safety, SSRF prevention, and privacy protections are core requirements.

## 1. URL & Origin Policy

- **Allowed schemes:** Only `http://` and `https://` are accepted. `file://`, `javascript:`, `data:`, `ftp://`, `ws://`, and URLs with embedded credentials (`user:pass@host`) are rejected.
- **Origin pinning:** Every run builds a `TargetScope` from `target.base_url` and explicit `target.allowed_origins`. Navigations and redirects to any origin outside `allowed_origins` are blocked.

## 2. DNS Resolution & Network Destination Policy

All target hostnames are resolved and checked with `ipaddress` (including unwrapping IPv4-mapped IPv6 addresses such as `::ffff:169.254.169.254`) before navigation and on redirect:

| Destination Class | Policy |
|---|---|
| Unspecified (`0.0.0.0`, `::`), multicast, reserved | **Always blocked** |
| Link-local & cloud metadata (`169.254.0.0/16`, `fe80::/10`) | **Always blocked** |
| Literal loopback (`localhost`, `127.0.0.1`, `::1`) | **Allowed** in `local` mode (or with `--allow-private-networks`) |
| Non-loopback hostname resolving to loopback (DNS rebinding) | **Blocked** |
| Private networks (`10/8`, `172.16/12`, `192.168/16`, `100.64/10`, `fc00::/7`) | **Blocked by default**; allowed only with `--allow-private-networks` (e.g., Docker Compose services or `host.docker.internal`) |
| Public / remote IPs | **Blocked by default**; requires explicit `--confirm-authorized` |

## 3. Execution & Container Boundaries

- Discovery is strictly read-only (`GET` navigations only; forms are never submitted).
- Scenarios use a strict 11-action allowlist with zero arbitrary JavaScript or shell execution.
- Docker containers run as non-root `pwuser` without `--privileged` or `/var/run/docker.sock`, and containerization is treated as defense-in-depth—not a complete sandbox against hostile websites.
