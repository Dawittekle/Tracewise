# Writing Deterministic Scenarios

Tracewise scenarios let you define repeatable user journeys without an LLM API key. See [Scenario Format Specification](../specifications/scenario-format.md) for the complete schema reference.

## Quick Example

```json
{
  "schema_version": 1,
  "id": "SC-001",
  "name": "Browse product catalog",
  "risk": "low",
  "steps": [
    {"action": "navigate", "target": "/"},
    {"action": "click", "target": {"test_id": "browse-products"}},
    {"action": "assert_visible", "target": {"role": "heading", "name": "Products"}}
  ]
}
```

## Validate, List, and Inspect Scenarios

```bash
tracewise scenario validate examples/scenarios
tracewise scenario list --dir examples/scenarios
tracewise scenario show SC-001 --dir examples/scenarios
```

## Locator Best Practices

Prefer resilient semantic locators in this order:
1. `test_id` (`data-testid` attribute)
2. `role` + `name` (ARIA role and accessible name)
3. `label` (form control `<label>` or `aria-label`)
4. `text` (visible text content)
5. `css` (only as a last resort)

## Risk & Sensitive Inputs

- Mark scenarios that submit forms or mutate state as `"risk": "medium"` or `"high"` (`requires_approval` is enforced automatically).
- Mark password/secret `fill` steps with `"sensitive": true` and use synthetic test accounts only.
