"""Draft CandidatePlan persistence and explicit human acceptance into scenarios/."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from tracewise.core.ai import CandidatePlan
from tracewise.core.errors import StorageError, ValidationError
from tracewise.storage.repository import RunRepository


class PlanRepository:
    """Manage draft AI plans under `.tracewise/plans/` and SQLite `ai_plans`."""

    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir
        self.plans_dir = workspace_dir / "plans"
        self.scenarios_dir = workspace_dir / "scenarios"
        self._runs = RunRepository(workspace_dir)

    def _plan_path(self, plan_id: str) -> Path:
        if "/" in plan_id or "\\" in plan_id or ".." in plan_id:
            raise ValidationError(f"Invalid plan ID '{plan_id}'.")
        return self.plans_dir / f"{plan_id}.json"

    def save_plan(self, plan: CandidatePlan) -> Path:
        """Persist CandidatePlan JSON and index metadata in SQLite `ai_plans`."""
        self.plans_dir.mkdir(parents=True, exist_ok=True)
        dest = self._plan_path(plan.plan_id)
        dest.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        rel_path = f"plans/{plan.plan_id}.json"
        self._runs.save_ai_plan_index(plan, plan_rel_path=rel_path)
        return dest

    def load_plan(self, plan_id: str) -> CandidatePlan:
        """Load a saved CandidatePlan by ID."""
        path = self._plan_path(plan_id)
        if not path.is_file():
            raise StorageError(
                f"AI candidate plan '{plan_id}' was not found.",
                hint="Run `tracewise ai plans list` to inspect available plans.",
            )
        return CandidatePlan.model_validate_json(path.read_text(encoding="utf-8"))

    def list_plans(self, *, limit: int = 20) -> list[dict[str, Any]]:
        """List indexed AI candidate plans ordered newest-first."""
        return self._runs.list_ai_plans(limit=limit)

    def accept_plan(
        self,
        plan_id: str,
        *,
        scenario_ids: Sequence[str] | None = None,
        overwrite: bool = False,
    ) -> list[Path]:
        """Promote selected scenarios from a draft CandidatePlan into `.tracewise/scenarios/`."""
        plan = self.load_plan(plan_id)
        if not plan.scenarios:
            raise ValidationError(
                f"Plan '{plan_id}' has no valid accepted scenarios to promote.",
                hint="Inspect rejected_scenarios via `tracewise ai plans show`.",
            )

        selected_set = set(scenario_ids) if scenario_ids else None
        chosen = [sc for sc in plan.scenarios if selected_set is None or sc.id in selected_set]
        if selected_set is not None:
            found_ids = {sc.id for sc in chosen}
            missing = sorted(selected_set - found_ids)
            if missing:
                raise ValidationError(
                    f"Scenario IDs not found in plan '{plan_id}': {', '.join(missing)}."
                )

        self.scenarios_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for sc in chosen:
            dest = self.scenarios_dir / f"{sc.id}.json"
            if dest.exists() and not overwrite:
                raise ValidationError(
                    f"Scenario file '{dest.name}' already exists in {self.scenarios_dir}.",
                    hint="Pass --overwrite to replace existing scenario files.",
                )
        for sc in chosen:
            dest = self.scenarios_dir / f"{sc.id}.json"
            dest.write_text(sc.model_dump_json(indent=2), encoding="utf-8")
            written.append(dest)
        return written
