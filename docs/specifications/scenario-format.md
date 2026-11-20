# Scenario Format Specification (`schema_version: 1`)

Tracewise scenarios are declarative, versioned test definitions validated strictly with Pydantic before any browser worker executes them. **JSON is the primary canonical format**, and **YAML** is also accepted through the exact same schema.

## Top-Level Fields

| Field | Type | Required | Description |
|---|---|---|---|
| `schema_version` | `1` | Yes | Must be integer `1` |
| `id` | `string` | Yes | `^[A-Za-z0-9_-]{1,64}$` |
| `name` | `string` | Yes | Human-readable title |
| `goal` | `string` | No | Intended user outcome |
| `preconditions` | `list[string]` | No | Expected starting conditions |
| `risk` | `"low" \| "medium" \| "high"` | No | Default `"low"`; `"medium"`/`"high"` automatically sets `requires_approval: true` |
| `requires_approval` | `bool` | No | Require explicit approval before execution |
| `tags` | `list[string]` | No | Optional categorization tags |
| `steps` | `list[ScenarioStep]` | Yes | `1..50` steps (bounded by `execution.max_actions_per_scenario`) |
| `metadata` | `dict[str, string]` | No | Optional string metadata |

## Supported Action Allowlist (11 Actions)

1. `navigate` (`target`: relative `/path` or authorized `http(s)://` URL)
2. `click` (`target`: `LocatorSpec`)
3. `fill` (`target`: `LocatorSpec`, `value`: string, optional `sensitive: bool`)
4. `select` (`target`: `LocatorSpec`, `value`: string)
5. `check` (`target`: `LocatorSpec`)
6. `uncheck` (`target`: `LocatorSpec`)
7. `wait_for` (`target`: `LocatorSpec`, `state`: `visible|hidden|attached|detached`, optional `timeout_ms`)
8. `assert_visible` (`target`: `LocatorSpec`)
9. `assert_text` (`target`: `LocatorSpec`, `expected`: string, `exact`: bool)
10. `assert_url` (`expected`: string, `match`: `exact|prefix|contains`)
11. `screenshot` (`name`: `^[A-Za-z0-9_-]{1,80}$`)

Unknown actions, extra fields, loops, arbitrary JavaScript, and shell execution are strictly rejected (`extra="forbid"`).

## `LocatorSpec`

At least one of `role`, `label`, `text`, `test_id`, or `css` must be provided. `name` may accompany `role` (e.g., `{"role": "link", "name": "Products"}`). Semantic locators (`test_id`, `role`, `label`, `text`) are preferred over brittle CSS selectors.
