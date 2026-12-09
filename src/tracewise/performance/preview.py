"""Dry-run preview formatter for LoadProfiles."""

from tracewise.core.performance import LOCAL_GENERATOR_DISCLAIMER, LoadProfile
from tracewise.core.target_policy import TargetScope


def format_dry_run_preview(profile: LoadProfile, scope: TargetScope) -> str:
    """Format a clear human-readable dry-run preview before load execution."""
    lines = [
        f"Performance Profile: {profile.id} — {profile.name}",
        f"Target Origin: {scope.base_origin}",
        f"Workload: {profile.vus} VUs for {profile.duration_seconds}s "
        f"(max_rps={profile.max_rps or 'unbounded'})",
        f"Thresholds: p95 < {profile.thresholds.p95_ms} ms, "
        f"error_rate < {profile.thresholds.max_error_rate:.2%}",
        f"Allowlisted Endpoints ({len(profile.endpoints)}):",
    ]
    for ep in profile.endpoints:
        lines.append(f"  - {ep.method} {ep.path}")
    lines.append(f"Note: {LOCAL_GENERATOR_DISCLAIMER}")
    return "\n".join(lines)
