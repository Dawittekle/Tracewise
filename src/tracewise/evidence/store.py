"""Artifact registration, SHA-256 hashing, and run evidence collection."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from tracewise.core.errors import StorageError
from tracewise.core.evidence import ArtifactKind, EvidenceArtifact, EvidenceRecord
from tracewise.core.execution import RunSummary
from tracewise.evidence.redactor import redact_text, redact_url


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    total_bytes = 0
    with path.open("rb") as handle:
        while chunk := handle.read(65_536):
            digest.update(chunk)
            total_bytes += len(chunk)
    return digest.hexdigest(), total_bytes


def register_artifact(
    file_path: Path,
    *,
    run_dir: Path,
    kind: ArtifactKind,
    artifact_id: str | None = None,
) -> EvidenceArtifact:
    """Validate artifact confinement within run_dir, hash it, and build EvidenceArtifact."""
    resolved_run = run_dir.expanduser().resolve()
    resolved_file = file_path.expanduser().resolve()
    if not resolved_file.is_relative_to(resolved_run):
        raise StorageError(
            f"Artifact path '{file_path}' escapes run directory '{run_dir}'.",
            hint="All evidence artifacts must reside inside the run directory.",
        )
    if not resolved_file.is_file():
        raise StorageError(f"Artifact file '{file_path}' does not exist.")

    sha256_hex, byte_size = _sha256_file(resolved_file)
    rel_path = resolved_file.relative_to(resolved_run).as_posix()
    visual_or_trace = kind in {"screenshot", "trace"}

    return EvidenceArtifact(
        id=artifact_id or f"art-{uuid.uuid4().hex[:10]}",
        kind=kind,
        relative_path=rel_path,
        sha256=sha256_hex,
        byte_size=byte_size,
        redacted=not visual_or_trace,
        may_contain_visible_pii=visual_or_trace,
    )


def collect_run_evidence(
    summary: RunSummary,
    *,
    run_dir: Path | None = None,
) -> tuple[list[EvidenceArtifact], list[EvidenceRecord]]:
    """Convert RunSummary outcomes and artifacts into redacted EvidenceRecords."""
    artifacts: list[EvidenceArtifact] = []
    records: list[EvidenceRecord] = []

    for worker in summary.results:
        scenario_artifact_ids: list[str] = []

        if run_dir is not None:
            for action in worker.action_results:
                if action.screenshot_path and Path(action.screenshot_path).is_file():
                    art = register_artifact(
                        Path(action.screenshot_path),
                        run_dir=run_dir,
                        kind="screenshot",
                    )
                    artifacts.append(art)
                    scenario_artifact_ids.append(art.id)

            if worker.failure_screenshot_path and Path(worker.failure_screenshot_path).is_file():
                art = register_artifact(
                    Path(worker.failure_screenshot_path),
                    run_dir=run_dir,
                    kind="screenshot",
                )
                artifacts.append(art)
                scenario_artifact_ids.append(art.id)

            if worker.trace_path and Path(worker.trace_path).is_file():
                art = register_artifact(
                    Path(worker.trace_path),
                    run_dir=run_dir,
                    kind="trace",
                )
                artifacts.append(art)
                scenario_artifact_ids.append(art.id)

        for action in worker.action_results:
            if action.status != "passed":
                records.append(
                    EvidenceRecord(
                        id=f"ev-{uuid.uuid4().hex[:10]}",
                        run_id=summary.run_id,
                        scenario_id=worker.scenario_id,
                        step_index=action.step_index,
                        timestamp=action.ended_at,
                        kind=f"action_{action.status}",
                        url=redact_url(action.url) if action.url else None,
                        detail=redact_text(
                            action.error_message or f"Action '{action.action}' {action.status}"
                        ),
                        artifact_ids=list(scenario_artifact_ids),
                        redacted=True,
                    )
                )

        for obs in worker.observations:
            records.append(
                EvidenceRecord(
                    id=f"ev-{uuid.uuid4().hex[:10]}",
                    run_id=summary.run_id,
                    scenario_id=worker.scenario_id,
                    step_index=obs.step_index,
                    timestamp=obs.timestamp,
                    kind=obs.kind,
                    url=redact_url(obs.url),
                    detail=redact_text(obs.message),
                    artifact_ids=list(scenario_artifact_ids),
                    redacted=True,
                )
            )

    return artifacts, records
