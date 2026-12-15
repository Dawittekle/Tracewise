"""Offline Markdown report renderer with HTML/tag escaping for untrusted text."""

from __future__ import annotations

import html

from tracewise.reporting.models import ReportBundle


def _safe_md(text: str) -> str:
    """Escape angle brackets and newlines so untrusted text cannot inject HTML or break tables."""
    escaped = html.escape(text, quote=True)
    return escaped.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def render_markdown_report(bundle: ReportBundle) -> str:
    """Render a readable, escaped Markdown report."""
    run = bundle.run
    passed = sum(1 for r in run.results if r.status == "passed")
    lines: list[str] = [
        f"# Tracewise Run Report — `{_safe_md(run.run_id)}`",
        "",
        f"- **Target:** `{_safe_md(run.base_url)}`",
        f"- **Status:** `{run.status.upper()}`",
        f"- **Scenarios:** {passed}/{len(run.results)} passed",
        f"- **Findings:** {len(run.findings)}",
        f"- **Duration:** {run.duration_ms} ms",
        f"- **Generated:** {bundle.generated_at.isoformat()}",
        "",
    ]

    if bundle.has_visual_artifacts:
        lines.extend([f"> **Privacy Notice:** {bundle.privacy_notice}", ""])

    lines.extend(
        [
            "## Scenarios",
            "",
            "| Scenario | Name | Status | Duration (ms) |",
            "|---|---|---|---:|",
        ]
    )
    for res in run.results:
        lines.append(
            f"| `{_safe_md(res.scenario_id)}` | {_safe_md(res.scenario_name)} | "
            f"`{res.status}` | {res.duration_ms} |"
        )
    lines.append("")

    lines.extend(["## Findings", ""])
    if not run.findings:
        lines.append("No findings were detected in this run.")
        lines.append("")
    else:
        for finding in run.findings:
            ev_list = ", ".join(f"`{e}`" for e in finding.evidence_ids) or "None"
            lines.extend(
                [
                    f"### {finding.id}: {_safe_md(finding.title)}",
                    "",
                    f"- **Status:** `{finding.status}` | **Severity:** `{finding.severity}` | "
                    f"**Confidence:** `{finding.confidence}` | "
                    f"**Occurrences:** {finding.occurrence_count}",
                    f"- **Route:** `{_safe_md(finding.route)}`",
                    f"- **Description:** {_safe_md(finding.description)}",
                    f"- **Evidence IDs:** {ev_list}",
                ]
            )
            if finding.reproduction_steps:
                lines.append("- **Reproduction steps:**")
                for step in finding.reproduction_steps:
                    lines.append(f"  - {_safe_md(step)}")
            if finding.suggested_next_action:
                next_act = _safe_md(finding.suggested_next_action)
                lines.append(f"- **Suggested next action:** {next_act}")
            lines.append("")

    if run.evidence_artifacts:
        lines.extend(["## Artifacts", ""])
        for art in run.evidence_artifacts:
            rel_safe = _safe_md(art.relative_path)
            lines.append(
                f"- `{art.id}` (`{art.kind}`): [{rel_safe}]({art.relative_path}) "
                f"({art.byte_size} bytes, sha256 `{art.sha256[:12]}...`)"
            )
        lines.append("")

    if bundle.performance_runs:
        lines.extend(["## API Performance Runs (Grafana k6)", ""])
        for perf in bundle.performance_runs:
            lines.extend(
                [
                    f"### Profile `{_safe_md(perf.profile_id)}` ({_safe_md(perf.target_origin)})",
                    "",
                    f"- **VUs / Duration:** {perf.vus} VUs for {perf.duration_seconds}s",
                    f"- **Requests:** {perf.total_requests} ({perf.rps:.1f} req/s, "
                    f"error_rate={perf.error_rate:.2%})",
                    f"- **Latency (ms):** avg={perf.latency_avg_ms:.1f}, "
                    f"p90={perf.latency_p90_ms:.1f}, p95={perf.latency_p95_ms:.1f}, "
                    f"max={perf.latency_max_ms:.1f}",
                    f"- **Thresholds Passed:** `{perf.thresholds_passed}`",
                    f"- **Generator:** `{_safe_md(perf.generator.runtime_mode)}` "
                    f"({perf.generator.cpu_count} CPUs, {_safe_md(perf.generator.os)})",
                    f"- **Note:** {perf.generator.disclaimer}",
                    "",
                ]
            )

    if bundle.ai_usage:
        lines.extend(
            [
                "## AI Planning Usage (BYOK)",
                "",
                "_Estimated provider cost (USD); local calculation only, not a provider invoice._",
                "",
            ]
        )
        for rec in bundle.ai_usage:
            cost_disp = (
                f"${rec.estimated_cost_usd} USD ({rec.cost_status})"
                if rec.estimated_cost_usd is not None
                else "cost unavailable"
            )
            in_tok = rec.input_tokens if rec.input_tokens is not None else "n/a"
            out_tok = rec.output_tokens if rec.output_tokens is not None else "n/a"
            lines.append(
                f"- `{_safe_md(rec.request_id)}` "
                f"(`{_safe_md(rec.provider)}/{_safe_md(rec.model_id)}`, `{rec.status}`): "
                f"in={in_tok}, out={out_tok}, cost={cost_disp}"
            )
        lines.append("")

    return "\n".join(lines)
