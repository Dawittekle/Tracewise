# Execution Lifecycle

Tracewise executes validated scenarios through a bounded, deterministic lifecycle designed for isolation and clean resource teardown.

## Sequence

1. **Load & Validate:** Configuration (`TracewiseConfig`), `TargetScope`, and scenarios (`Scenario` `schema_version: 1`) are validated before launching any browser.
2. **Approval Gate:** Any scenario with `risk` in `{"medium", "high"}` (or `requires_approval: true`) requires interactive confirmation or `--approve-risky`.
3. **Bounded Orchestration:**
   - Default `workers: 1` (hard ceiling `8`; no auto-scaling).
   - `max_scenarios: 10` (hard ceiling `20`).
   - `action_timeout_ms: 15000` (hard ceiling `60000`).
   - `scenario_timeout_seconds: 180` (hard ceiling `600`).
4. **Context Isolation:** Each scenario receives a fresh Playwright `BrowserContext` (`storage_state=None`) and a `context.route("**/*", ...)` policy interceptor enforcing `TargetScope` on every request and redirect.
5. **Cleanup on Any Outcome:** Whether a scenario passes, fails an assertion, times out, or receives cancellation (`SIGINT`/`CancelledError`), `finally` blocks save available failure screenshots/traces within short teardown timeouts and close `context` and `browser`.
