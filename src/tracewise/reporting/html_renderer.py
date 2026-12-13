"""Offline, auto-escaped HTML report renderer using Jinja2."""

from __future__ import annotations

import base64
import re
from functools import lru_cache
from importlib.resources import files

from jinja2 import Environment, PackageLoader, select_autoescape
from markupsafe import Markup

from tracewise.reporting.models import ReportBundle

_JINJA_ENV = Environment(
    loader=PackageLoader("tracewise.reporting", "templates"),
    autoescape=select_autoescape(enabled_extensions=("html", "xml", "j2"), default=True),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _load_trusted_svg(filename: str) -> Markup:
    """Load a packaged static SVG asset and verify it contains no active content."""
    raw = files("tracewise.reporting.assets").joinpath(filename).read_text(encoding="utf-8")
    stripped = raw.replace('xmlns="http://www.w3.org/2000/svg"', "")
    if "<svg" not in raw or re.search(r"<(script|foreignObject|iframe|image)\b", raw, re.I):
        raise ValueError(f"Unsafe SVG asset '{filename}'.")
    if re.search(r"\bon[a-z]+\s*=", stripped, re.I) or re.search(r"https?://", stripped, re.I):
        raise ValueError(f"External or scripted content detected in SVG '{filename}'.")
    return Markup(raw)


@lru_cache(maxsize=1)
def _load_static_brand_context() -> dict[str, object]:
    """Load packaged brand SVGs and base64-encoded IBM Plex WOFF2 fonts once."""
    font_pkg = files("tracewise.reporting.assets.fonts")

    def _b64(name: str) -> str:
        data = font_pkg.joinpath(name).read_bytes()
        if data[:4] != b"wOF2":
            raise ValueError(f"Invalid WOFF2 font binary '{name}'.")
        return base64.b64encode(data).decode("ascii")

    return {
        "brand_mark_svg": _load_trusted_svg("tracewise-mark.svg"),
        "brand_mark_reversed_svg": _load_trusted_svg("tracewise-mark-reversed.svg"),
        "font_sans_400_b64": _b64("ibm-plex-sans-latin-400.woff2"),
        "font_sans_600_b64": _b64("ibm-plex-sans-latin-600.woff2"),
        "font_mono_400_b64": _b64("ibm-plex-mono-latin-400.woff2"),
        "font_mono_600_b64": _b64("ibm-plex-mono-latin-600.woff2"),
    }


def render_html_report(bundle: ReportBundle) -> str:
    """Render an offline, XSS-safe HTML report with embedded brand assets and fonts."""
    template = _JINJA_ENV.get_template("report.html.j2")
    passed = sum(1 for r in bundle.run.results if r.status == "passed")
    return template.render(
        bundle=bundle,
        run=bundle.run,
        passed_count=passed,
        total_scenarios=len(bundle.run.results),
        **_load_static_brand_context(),
    )
