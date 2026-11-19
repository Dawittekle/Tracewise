# ApplicationModel Specification (`schema_version: 1`)

`tracewise scan` writes a versioned `ApplicationModel` JSON file (default `.tracewise/app_model.json`).

## Read-Only Discovery Guarantees

- Only `GET` navigations are performed; buttons are never clicked and forms are never submitted.
- Every navigation and redirect is validated against `TargetScope` (`target_policy`).
- `<input type="password">` and form field values are never collected or persisted.

## Top-Level Schema (`schema_version: 1`)

- `schema_version`: Always `1`.
- `generated_at`: UTC ISO-8601 timestamp.
- `base_url` / `base_origin`: Normalized entry URL and canonical origin.
- `routes[]`: List of `RouteRecord` (`path`, `url`, `depth`, `status_code`, `title`, `headings`, `links`, `elements`, `forms`, `reachable`, `error`).
- `observed_endpoints[]`: Passive first-party `xhr`/`fetch` endpoints (`method`, `path`, `status_codes`).
- `warnings[]`: Non-fatal `origin_blocked`, `redirect_blocked`, `scheme_rejected`, `limit_reached`, and `navigation_error` records.
- `stats`: `routes_visited`, `routes_skipped`, `navigations_attempted`, `max_depth_reached`, `duration_ms`.

## Known Limitations

- Client-side single-page-app routes reachable only by clicking non-`<a href>` JavaScript handlers are not traversed during read-only discovery.
