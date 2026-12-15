"""`tracewise ai` CLI subcommands (`auth add|status|remove`, `providers`)."""

from __future__ import annotations

import asyncio
import getpass
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, cast

import typer
from rich import box
from rich.table import Table

from tracewise.cli.console import emit_json, get_console_context
from tracewise.cli.progress import trace_status
from tracewise.config.loader import load_config
from tracewise.config.workspace import resolve_workspace_dir
from tracewise.core.ai import ProviderId
from tracewise.core.errors import (
    EXIT_USAGE_OR_VALIDATION,
    ConsentRequiredError,
    CredentialError,
    StorageError,
    TracewiseError,
)
from tracewise.credentials.resolver import (
    PROVIDER_ENV_VARS,
    inspect_credential_status,
    remove_credential,
    store_credential,
)
from tracewise.llm.budget import ESTIMATE_DISCLAIMER
from tracewise.llm.registry import (
    DEFAULT_MODELS,
    SUPPORTED_PROVIDERS,
    is_sdk_installed,
    list_provider_capabilities,
    sdk_install_hint,
)
from tracewise.planning.planner import build_planning_preview, generate_candidate_plan
from tracewise.planning.profiles import resolve_profiles
from tracewise.planning.repository import PlanRepository
from tracewise.storage.repository import RunRepository

ai_app = typer.Typer(
    name="ai",
    help="Manage BYOK AI provider credentials and inspect supported models.",
    no_args_is_help=True,
)

auth_app = typer.Typer(
    name="auth",
    help="Manage local OS-keychain BYOK API credentials (never stored in config or SQLite).",
    no_args_is_help=True,
)
ai_app.add_typer(auth_app, name="auth")

plans_app = typer.Typer(
    name="plans",
    help="Inspect and accept draft AI candidate scenario plans.",
    no_args_is_help=True,
)
ai_app.add_typer(plans_app, name="plans")


def _validate_provider(provider: str) -> ProviderId:
    normalized = provider.strip().lower()
    if normalized not in SUPPORTED_PROVIDERS:
        supported = ", ".join(SUPPORTED_PROVIDERS)
        raise typer.BadParameter(
            f"Unsupported provider '{provider}'. Supported providers: {supported}."
        )
    return cast(Literal["openai", "anthropic", "gemini"], normalized)


def _read_hidden_api_key(provider: ProviderId) -> str:
    if not sys.stdin.isatty():
        raise CredentialError(
            "Hidden API key entry requires an interactive TTY.",
            code="tty_required",
            hint=(
                f"Set {PROVIDER_ENV_VARS[provider]} in your environment "
                "for CI/non-interactive runs."
            ),
        )
    return getpass.getpass(f"Enter {provider} API key (hidden): ")


@auth_app.command("add")
def auth_add_cmd(
    provider: Annotated[
        str,
        typer.Argument(help="Provider name: openai, anthropic, or gemini."),
    ],
) -> None:
    """Store an API key in an approved OS keyring backend via a hidden prompt."""
    pid = _validate_provider(provider)
    secret = _read_hidden_api_key(pid)
    backend_path = store_credential(pid, secret)
    ctx = get_console_context()
    if not ctx.quiet:
        ctx.out.print(
            f"[success]Stored credential for '{pid}' in OS keyring[/success] "
            f"[muted]({backend_path})[/muted]."
        )


@auth_app.command("remove")
def auth_remove_cmd(
    provider: Annotated[
        str,
        typer.Argument(help="Provider name: openai, anthropic, or gemini."),
    ],
) -> None:
    """Delete a stored API key for a provider from the OS keyring."""
    pid = _validate_provider(provider)
    removed = remove_credential(pid)
    ctx = get_console_context()
    if ctx.quiet:
        return
    if removed:
        ctx.out.print(f"[success]Removed stored keyring credential for '{pid}'.[/success]")
    else:
        ctx.out.print(f"[muted]No stored keyring credential found for '{pid}'.[/muted]")


@auth_app.command("status")
def auth_status_cmd(
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Filter status to a single provider."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit credential status as JSON."),
    ] = False,
) -> None:
    """Show BYOK credential and OS keyring status without printing any secret fragments."""
    targets: tuple[ProviderId, ...] = (
        (_validate_provider(provider),) if provider is not None else SUPPORTED_PROVIDERS
    )

    statuses = [inspect_credential_status(pid) for pid in targets]
    payload = [
        {
            "provider": st.provider,
            "configured": st.configured,
            "source": st.source,
            "env_var": st.env_var,
            "backend_path": st.backend_path,
            "backend_approved": st.backend_approved,
            "sdk_installed": is_sdk_installed(st.provider),
            "note": st.note,
        }
        for st in statuses
    ]

    if json_output:
        emit_json(json.dumps(payload, indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return

    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column("Provider", style="command", no_wrap=True)
    table.add_column("Configured", no_wrap=True)
    table.add_column("Source", no_wrap=True)
    table.add_column("Env Var", style="muted", no_wrap=True)
    table.add_column("Keyring Backend", style="path")
    table.add_column("SDK", no_wrap=True)

    for item in payload:
        configured_str = "[success]yes[/success]" if item["configured"] else "[muted]no[/muted]"
        sdk_str = (
            "[success]installed[/success]" if item["sdk_installed"] else "[muted]missing[/muted]"
        )
        backend_str = str(item["backend_path"] or "unavailable")
        if item["backend_path"] and not item["backend_approved"]:
            backend_str = f"[warning]{backend_str} (unapproved)[/warning]"
        table.add_row(
            str(item["provider"]),
            configured_str,
            str(item["source"]),
            str(item["env_var"]),
            backend_str,
            sdk_str,
        )
    ctx.out.print(table)


@ai_app.command("providers")
def providers_cmd(
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Filter models to a single provider."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit supported providers and models as JSON."),
    ] = False,
) -> None:
    """List supported BYOK providers, curated models, capabilities, and SDK status."""
    filter_pid = _validate_provider(provider) if provider is not None else None
    caps = list_provider_capabilities(filter_pid)
    target_providers = (filter_pid,) if filter_pid is not None else SUPPORTED_PROVIDERS

    payload = {
        "providers": [
            {
                "provider": pid,
                "default_model": DEFAULT_MODELS[pid],
                "env_var": PROVIDER_ENV_VARS[pid],
                "sdk_installed": is_sdk_installed(pid),
                "install_hint": sdk_install_hint(pid),
            }
            for pid in target_providers
        ],
        "models": [cap.model_dump(mode="json") for cap in caps],
    }

    if json_output:
        emit_json(json.dumps(payload, indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return

    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column("Provider", style="command", no_wrap=True)
    table.add_column("Model ID", no_wrap=True)
    table.add_column("Default", no_wrap=True)
    table.add_column("Structured", no_wrap=True)
    table.add_column("Caching", no_wrap=True)
    table.add_column("SDK", no_wrap=True)

    for cap in caps:
        is_def = "yes" if DEFAULT_MODELS[cap.provider] == cap.model_id else ""
        sdk_str = (
            "[success]yes[/success]" if is_sdk_installed(cap.provider) else "[muted]no[/muted]"
        )
        table.add_row(
            cap.provider,
            cap.model_id,
            is_def,
            "yes" if cap.supports_structured_outputs else "no",
            "yes" if cap.supports_prompt_caching else "no",
            sdk_str,
        )
    ctx.out.print(table)


@ai_app.command("plan")
def plan_cmd(
    goal: Annotated[
        str,
        typer.Option("--goal", "-g", help="Testing goal for candidate scenario generation."),
    ] = "Verify core user journeys and error states safely.",
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Provider: openai, anthropic, or gemini."),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option("--model", "-m", help="Pinned model ID for the selected provider."),
    ] = None,
    profile: Annotated[
        list[str] | None,
        typer.Option("--profile", help="Behavioral profile(s) to target (repeatable)."),
    ] = None,
    exclude_route: Annotated[
        list[str] | None,
        typer.Option("--exclude-route", help="Route glob or prefix to omit from AI payload."),
    ] = None,
    exclude_endpoints: Annotated[
        bool,
        typer.Option("--exclude-endpoints", help="Omit observed API endpoint paths."),
    ] = False,
    exclude_headings: Annotated[
        bool,
        typer.Option("--exclude-headings", help="Omit page headings from outbound payload."),
    ] = False,
    max_routes: Annotated[
        int,
        typer.Option("--max-routes", min=1, max=50, help="Max routes included in AI payload."),
    ] = 25,
    max_usd: Annotated[
        float | None,
        typer.Option(
            "--max-usd",
            min=0.01,
            max=5.00,
            help="Override max estimated USD budget for this planning call.",
        ),
    ] = None,
    require_known_price: Annotated[
        bool,
        typer.Option(
            "--require-known-price",
            help="Abort pre-flight if the selected model has no bundled USD pricing.",
        ),
    ] = False,
    preview_only: Annotated[
        bool,
        typer.Option("--preview", help="Preview outbound payload offline without network calls."),
    ] = False,
    consent_send_data: Annotated[
        bool,
        typer.Option(
            "--consent-send-data",
            help="Explicitly authorize sending the minimized summary to the selected provider.",
        ),
    ] = False,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit preview or generated CandidatePlan as JSON."),
    ] = False,
) -> None:
    """Preview or generate a non-executable draft CandidatePlan from the latest scan."""
    ws_dir = resolve_workspace_dir(workspace)
    cfg = load_config(workspace=ws_dir)
    app_model = RunRepository(ws_dir).get_latest_application_model()
    if app_model is None:
        raise StorageError(
            "No scanned ApplicationModel found in this workspace.",
            hint="Run `tracewise scan <url>` first before generating an AI plan.",
        )

    raw_provider = provider or cfg.ai.default_provider
    if raw_provider is None:
        raise typer.BadParameter(
            "No provider specified. Pass --provider (openai, anthropic, or gemini) "
            "or set ai.default_provider in tracewise.yaml."
        )
    pid = _validate_provider(raw_provider)
    chosen_model = model or cfg.ai.default_model
    chosen_profiles = resolve_profiles(profile)

    preview = build_planning_preview(
        app_model=app_model,
        provider=pid,
        model_id=chosen_model,
        goal=goal,
        profiles=chosen_profiles,
        max_routes=max_routes,
        max_output_tokens=cfg.ai.max_output_tokens_per_request,
        exclude_routes=exclude_route or (),
        exclude_endpoints=exclude_endpoints,
        exclude_headings=exclude_headings,
    )

    if preview_only:
        preview_payload = {
            "mode": "preview",
            "provider": preview.provider,
            "model_id": preview.model_id,
            "outbound_host": preview.outbound_host,
            "privacy_notice": preview.privacy_notice,
            "excluded_summary": list(preview.excluded_summary),
            "estimated_input_tokens": preview.estimated_input_tokens,
            "max_output_tokens": preview.max_output_tokens,
            "estimated_cost_label": preview.estimated_cost_label,
            "payload_sha256": preview.payload_sha256,
            "prompt_template_version": preview.prompt_template_version,
            "sanitized_app": preview.sanitized_app.model_dump(mode="json"),
        }
        if json_output:
            emit_json(json.dumps(preview_payload, indent=2))
            return
        ctx = get_console_context()
        if not ctx.quiet:
            ctx.out.print(f"[heading]AI Planning Preview[/heading] ({preview.provider})")
            ctx.out.print(f"Model: [command]{preview.model_id}[/command]")
            ctx.out.print(f"Outbound host: [path]{preview.outbound_host}[/path]")
            ctx.out.print(f"Privacy: {preview.privacy_notice}")
            ctx.out.print(
                f"Estimated tokens: ~{preview.estimated_input_tokens} in / "
                f"max {preview.max_output_tokens} out | Cost: {preview.estimated_cost_label}"
            )
            ctx.out.print(f"Payload SHA-256: [muted]{preview.payload_sha256}[/muted]")
            ctx.out.print(preview.sanitized_app.model_dump_json(indent=2))
        return

    consent = consent_send_data
    if not consent and sys.stdin.isatty() and not json_output:
        ctx = get_console_context()
        ctx.out.print(
            f"Outbound AI call -> [command]{preview.provider}/{preview.model_id}[/command] "
            f"at [path]{preview.outbound_host}[/path] "
            f"(~{preview.estimated_input_tokens} input tokens)"
        )
        ctx.out.print(f"[muted]{preview.privacy_notice}[/muted]")
        consent = typer.confirm(
            "Send this minimized application summary to the selected provider?",
            default=False,
        )
    if not consent:
        raise ConsentRequiredError(
            "Outbound AI planning aborted without explicit consent.",
            hint="Confirm interactively or pass --consent-send-data in non-interactive runs.",
        )

    effective_max_usd = max_usd if max_usd is not None else cfg.ai.max_estimated_usd_per_plan
    if json_output:
        plan, usage_rec = asyncio.run(
            generate_candidate_plan(
                workspace_dir=ws_dir,
                preview=preview,
                goal=goal,
                profiles=chosen_profiles,
                consent_granted=True,
                max_actions_per_scenario=cfg.execution.max_actions_per_scenario,
                max_input_tokens_limit=cfg.ai.max_input_tokens_per_request,
                max_output_tokens_limit=cfg.ai.max_output_tokens_per_request,
                max_estimated_usd=effective_max_usd,
                require_known_price=require_known_price,
            )
        )
        emit_json(
            json.dumps(
                {
                    "plan": plan.model_dump(mode="json"),
                    "usage": usage_rec.model_dump(mode="json"),
                },
                indent=2,
            )
        )
        return

    with trace_status(f"Planning draft scenarios with {preview.provider}/{preview.model_id}..."):
        plan, usage_rec = asyncio.run(
            generate_candidate_plan(
                workspace_dir=ws_dir,
                preview=preview,
                goal=goal,
                profiles=chosen_profiles,
                consent_granted=True,
                max_actions_per_scenario=cfg.execution.max_actions_per_scenario,
                max_input_tokens_limit=cfg.ai.max_input_tokens_per_request,
                max_output_tokens_limit=cfg.ai.max_output_tokens_per_request,
                max_estimated_usd=effective_max_usd,
                require_known_price=require_known_price,
            )
        )

    ctx = get_console_context()
    if not ctx.quiet:
        ctx.out.print(
            f"[success]Saved draft plan[/success] [command]{plan.plan_id}[/command] "
            f"({len(plan.scenarios)} valid, {len(plan.rejected_scenarios)} quarantined)."
        )
        ctx.out.print(
            f"Next: run `tracewise ai plans show {plan.plan_id}` or "
            f"`tracewise ai plans accept {plan.plan_id}`."
        )


@ai_app.command("usage")
def usage_cmd(
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="Filter usage records by provider."),
    ] = None,
    since: Annotated[
        str | None,
        typer.Option("--since", help="Filter records with started_at >= ISO timestamp."),
    ] = None,
    limit: Annotated[
        int,
        typer.Option("--limit", "-n", min=1, max=500, help="Maximum records to aggregate."),
    ] = 100,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit usage ledger summary as JSON."),
    ] = False,
) -> None:
    """Inspect recorded BYOK LLM token usage and estimated local USD costs."""
    ws_dir = resolve_workspace_dir(workspace)
    filter_pid = _validate_provider(provider) if provider is not None else None
    records = RunRepository(ws_dir).list_llm_requests(
        provider=filter_pid,
        since_iso=since,
        limit=limit,
    )

    total_in = sum(r.input_tokens or 0 for r in records)
    total_cached = sum(r.cached_input_tokens or 0 for r in records)
    total_out = sum(r.output_tokens or 0 for r in records)
    total_reasoning = sum(r.reasoning_tokens or 0 for r in records)
    priced_records = [r for r in records if r.estimated_cost_usd is not None]
    unpriced_count = len(records) - len(priced_records)
    usd_sum = sum(
        (Decimal(r.estimated_cost_usd) for r in priced_records if r.estimated_cost_usd),
        Decimal("0"),
    )
    total_usd = f"{usd_sum:.6f}" if priced_records else None

    payload = {
        "disclaimer": ESTIMATE_DISCLAIMER,
        "request_count": len(records),
        "unpriced_count": unpriced_count,
        "total_input_tokens": total_in,
        "total_cached_input_tokens": total_cached,
        "total_output_tokens": total_out,
        "total_reasoning_tokens": total_reasoning,
        "estimated_total_usd": total_usd,
        "records": [r.model_dump(mode="json") for r in records],
    }

    if json_output:
        emit_json(json.dumps(payload, indent=2))
        return

    ctx = get_console_context()
    if ctx.quiet:
        return
    if not records:
        ctx.out.print("[muted]No recorded AI usage entries found.[/muted]")
        return

    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column("Request ID", style="command", no_wrap=True)
    table.add_column("Provider / Model", no_wrap=True)
    table.add_column("Status", no_wrap=True)
    table.add_column("In / Out", justify="right", no_wrap=True)
    table.add_column("Est. Cost (USD)", justify="right", no_wrap=True)
    for rec in records:
        in_str = str(rec.input_tokens) if rec.input_tokens is not None else "n/a"
        out_str = str(rec.output_tokens) if rec.output_tokens is not None else "n/a"
        cost_str = (
            f"${rec.estimated_cost_usd} ({rec.cost_status})"
            if rec.estimated_cost_usd is not None
            else "cost unavailable"
        )
        table.add_row(
            rec.request_id,
            f"{rec.provider}/{rec.model_id}",
            rec.status,
            f"{in_str} / {out_str}",
            cost_str,
        )
    ctx.out.print(table)
    usd_disp = f"${total_usd} USD" if total_usd is not None else "cost unavailable"
    ctx.out.print(f"Total: {len(records)} request(s), {total_in} in / {total_out} out, {usd_disp}")
    ctx.out.print(f"[muted]{ESTIMATE_DISCLAIMER}[/muted]")


@plans_app.command("list")
def plans_list_cmd(
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    limit: Annotated[
        int,
        typer.Option("--limit", "-n", min=1, max=200, help="Maximum plans to list."),
    ] = 20,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit draft plan index as JSON."),
    ] = False,
) -> None:
    """List saved AI draft CandidatePlans."""
    ws_dir = resolve_workspace_dir(workspace)
    rows = PlanRepository(ws_dir).list_plans(limit=limit)
    if json_output:
        emit_json(json.dumps(rows, indent=2))
        return
    ctx = get_console_context()
    if ctx.quiet:
        return
    if not rows:
        ctx.out.print("[muted]No AI candidate plans found.[/muted]")
        return
    table = Table(box=box.SIMPLE_HEAD, show_edge=False, pad_edge=False)
    table.add_column("Plan ID", style="command", no_wrap=True)
    table.add_column("Provider / Model", no_wrap=True)
    table.add_column("Valid", justify="right", no_wrap=True)
    table.add_column("Rejected", justify="right", no_wrap=True)
    table.add_column("Created", style="muted", no_wrap=True)
    for r in rows:
        table.add_row(
            str(r["plan_id"]),
            f"{r['provider']}/{r['model_id']}",
            str(r["scenario_count"]),
            str(r["rejected_count"]),
            str(r["created_at"]),
        )
    ctx.out.print(table)


@plans_app.command("show")
def plans_show_cmd(
    plan_id: Annotated[str, typer.Argument(help="CandidatePlan ID to inspect.")],
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit full CandidatePlan JSON."),
    ] = False,
) -> None:
    """Inspect a saved draft CandidatePlan before accepting scenarios."""
    ws_dir = resolve_workspace_dir(workspace)
    plan = PlanRepository(ws_dir).load_plan(plan_id)
    if json_output:
        emit_json(plan.model_dump_json(indent=2))
        return
    ctx = get_console_context()
    if ctx.quiet:
        return
    ctx.out.print(f"[heading]Plan {plan.plan_id}[/heading] ({plan.provider}/{plan.model_id})")
    ctx.out.print(f"Goal: {plan.goal}")
    ctx.out.print(
        f"Scenarios: {len(plan.scenarios)} valid | {len(plan.rejected_scenarios)} quarantined"
    )
    for sc in plan.scenarios:
        ctx.out.print(
            f"  - [command]{sc.id}[/command] ({sc.risk}, approval={sc.requires_approval}): "
            f"{sc.name}"
        )
    for rej in plan.rejected_scenarios:
        ctx.out.print(
            f"  - [warning]REJECTED {rej.scenario_id or '?'}[/warning] [{rej.code}]: {rej.reason}"
        )


@plans_app.command("accept")
def plans_accept_cmd(
    plan_id: Annotated[str, typer.Argument(help="CandidatePlan ID to promote.")],
    scenario_id: Annotated[
        list[str] | None,
        typer.Option("--scenario", "-s", help="Specific scenario ID(s) to accept."),
    ] = None,
    overwrite: Annotated[
        bool,
        typer.Option("--overwrite", help="Overwrite existing scenario files with same ID."),
    ] = False,
    workspace: Annotated[
        Path | None,
        typer.Option("--workspace", "-w", help="Workspace directory (defaults to .tracewise)."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit accepted scenario paths as JSON."),
    ] = False,
) -> None:
    """Promote validated draft scenarios into `.tracewise/scenarios/` for `tracewise test`."""
    ws_dir = resolve_workspace_dir(workspace)
    written = PlanRepository(ws_dir).accept_plan(
        plan_id,
        scenario_ids=scenario_id,
        overwrite=overwrite,
    )
    if json_output:
        emit_json(json.dumps({"plan_id": plan_id, "written": [str(p) for p in written]}, indent=2))
        return
    ctx = get_console_context()
    if not ctx.quiet:
        ctx.out.print(f"[success]Accepted {len(written)} scenario(s)[/success] from {plan_id}:")
        for p in written:
            ctx.out.print(f"  - [path]{p}[/path]")


__all__ = ["EXIT_USAGE_OR_VALIDATION", "TracewiseError", "ai_app", "auth_app", "plans_app"]
