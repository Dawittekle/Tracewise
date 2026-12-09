"""`tracewise load` CLI command for controlled Grafana k6 API load testing."""

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer

from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.errors import EXIT_FAILURE, PerformanceError
from tracewise.performance.parser import build_generator_environment, parse_k6_summary
from tracewise.performance.preview import format_dry_run_preview
from tracewise.performance.runner import enforce_load_approval, run_k6_profile
from tracewise.performance.script_generator import generate_k6_script
from tracewise.performance.validator import load_and_validate_profile, validate_load_profile
from tracewise.storage.repository import RunRepository


def load_command(
    profile_path: Annotated[
        Path,
        typer.Option("--profile", "-p", help="Path to LoadProfile YAML/JSON file."),
    ],
    url: Annotated[
        str | None,
        typer.Option("--url", help="Override profile target_base_url."),
    ] = None,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", "-c", help="Explicit path to config.yaml."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview workload and write script.js without running k6."),
    ] = False,
    approve_load: Annotated[
        bool,
        typer.Option("--approve-load", help="Approve executing the load profile."),
    ] = False,
    confirm_target: Annotated[
        str | None,
        typer.Option(
            "--confirm-target",
            help="Exact target origin required with --approve-load (e.g. http://127.0.0.1:8000).",
        ),
    ] = None,
    allow_private_networks: Annotated[
        bool,
        typer.Option("--allow-private-networks", help="Allow private/Compose target IPs."),
    ] = False,
    confirm_authorized: Annotated[
        bool,
        typer.Option("--confirm-authorized", help="Confirm remote target authorization."),
    ] = False,
    import_summary: Annotated[
        Path | None,
        typer.Option(
            "--import-summary",
            help="Import an externally generated k6 summary.json (e.g. from grafana/k6 container).",
        ),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit LoadRunMetrics JSON to stdout."),
    ] = False,
) -> None:
    """Run or preview a bounded, explicitly approved Grafana k6 API load profile."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(config_path=config_path, workspace=ws_dir)

    profile, scope = load_and_validate_profile(
        profile_path,
        max_vus=cfg.performance.max_vus,
        max_duration_seconds=cfg.performance.max_duration_seconds,
        environment=cfg.target.environment,
        allow_private_networks=allow_private_networks or cfg.target.allow_private_networks,
        allow_remote_confirmed=confirm_authorized,
    )
    if url is not None:
        profile = profile.model_copy(update={"target_base_url": url})
        profile, scope = validate_load_profile(
            profile,
            max_vus=cfg.performance.max_vus,
            max_duration_seconds=cfg.performance.max_duration_seconds,
            environment=cfg.target.environment,
            allow_private_networks=allow_private_networks or cfg.target.allow_private_networks,
            allow_remote_confirmed=confirm_authorized,
        )

    perf_id = f"perf-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    perf_dir = (ws_dir / "performance" / perf_id).resolve()

    if dry_run:
        perf_dir.mkdir(parents=True, exist_ok=True)
        script_file = perf_dir / "script.js"
        script_file.write_text(generate_k6_script(profile), encoding="utf-8")
        typer.echo(format_dry_run_preview(profile, scope))
        typer.echo(f"\nGenerated k6 script: {script_file}")
        return

    if import_summary is not None:
        try:
            raw_summary = json.loads(import_summary.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PerformanceError(f"Unable to read k6 summary '{import_summary}': {exc}") from exc
        now = datetime.now(UTC)
        metrics = parse_k6_summary(
            raw_summary,
            profile=profile,
            target_origin=scope.base_origin,
            generator=build_generator_environment(k6_version="external"),
            started_at=now,
            ended_at=now,
        )
    else:
        enforce_load_approval(
            profile,
            scope,
            approve_load=approve_load,
            confirm_target=confirm_target,
        )
        metrics = run_k6_profile(profile, scope, output_dir=perf_dir)

    RunRepository(ws_dir).save_load_run(perf_id, metrics)

    if json_output:
        typer.echo(metrics.model_dump_json(indent=2))
    else:
        typer.echo(
            f"Load Run {perf_id} ({metrics.profile_id}): "
            f"{metrics.total_requests} reqs, {metrics.rps:.1f} req/s, "
            f"p95={metrics.latency_p95_ms:.1f}ms, error_rate={metrics.error_rate:.2%}, "
            f"thresholds_passed={metrics.thresholds_passed}"
        )
        typer.echo(f"Disclaimer: {metrics.generator.disclaimer}")

    if not metrics.thresholds_passed:
        raise typer.Exit(code=EXIT_FAILURE)
