"""Deterministic JSON report renderers."""

import json

from tracewise.reporting.models import ReportBundle


def render_json_report(bundle: ReportBundle) -> str:
    """Render the full versioned ReportBundle as formatted JSON."""
    return bundle.model_dump_json(indent=2)


def render_findings_json(bundle: ReportBundle) -> str:
    """Render deduplicated findings as a standalone versioned JSON document."""
    payload = {
        "schema_version": bundle.schema_version,
        "run_id": bundle.run.run_id,
        "findings": [f.model_dump(mode="json") for f in bundle.run.findings],
    }
    return json.dumps(payload, indent=2)
