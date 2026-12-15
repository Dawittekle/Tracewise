# AI Plan Format Specification (`plan_schema_version: 1`)

AI planning produces a non-executable **draft** `CandidatePlan` envelope stored locally under `.tracewise/plans/<plan_id>.json`.

## 1. Wire Contract vs. Execution Contract

- **Execution Contract (`Scenario` `schema_version: 1`):** Unchanged. AI does not introduce a second executable scenario format.
- **LLM Wire Contract (`ProposedScenarioResponse`):** Tailored to the intersection of OpenAI `strict: True`, Anthropic `output_config`, and Gemini `response_json_schema`:
  - `extra="forbid"` (`additionalProperties: false` on all objects).
  - Omits free-form `dict` fields (`metadata`) and authoritative `risk` / `requires_approval` / `schema_version`.
  - Converted locally into `Scenario` v1 with Tracewise-recomputed `risk` and provenance metadata (`source: "ai_draft"`).

## 2. `CandidatePlan` Envelope (`plan_schema_version: 1`)

- `plan_schema_version`: Always `1`.
- `plan_id`: Unique local identifier (`plan-YYYYMMDDTHHMMSSZ-<hex>`).
- `created_at`: UTC ISO-8601 timestamp.
- `provider` (`openai | anthropic | gemini`) and exact `model_id`.
- `prompt_template_version`: Immutable prompt template identifier.
- `app_model_schema_version` (`1`) and `app_model_sha256` (hash of the `SanitizedAppModel` sent).
- `base_origin`, `goal`, and `profiles[]` (`first_time_user`, `task_focused_user`, `impatient_user`, `edge_case_user`, `returning_user`, `role_restricted_user`).
- `scenarios[]`: Validated `Scenario` v1 drafts ready for human review (`tracewise ai plans show` / `accept`).
- `rejected_scenarios[]`: Quarantined proposals (`scenario_id`, `name`, `reason`, `code`) that failed schema, policy, or grounding validation.
- `assumptions[]`, `coverage_notes[]`, and `usage_request_ids[]`.
