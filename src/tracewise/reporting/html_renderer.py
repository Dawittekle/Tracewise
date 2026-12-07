"""Offline, auto-escaped HTML report renderer using Jinja2."""

from __future__ import annotations

from jinja2 import Environment, PackageLoader, select_autoescape

from tracewise.reporting.models import ReportBundle

_JINJA_ENV = Environment(
    loader=PackageLoader("tracewise.reporting", "templates"),
    autoescape=select_autoescape(enabled_extensions=("html", "xml", "j2"), default=True),
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_html_report(bundle: ReportBundle) -> str:
    """Render an offline, XSS-safe HTML report."""
    template = _JINJA_ENV.get_template("report.html.j2")
    passed = sum(1 for r in bundle.run.results if r.status == "passed")
    return template.render(
        bundle=bundle,
        run=bundle.run,
        passed_count=passed,
        total_scenarios=len(bundle.run.results),
    )
