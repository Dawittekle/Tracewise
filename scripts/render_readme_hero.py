"""Generate the animated wide README hero GIF (`docs/brand/png/tracewise-readme-hero.gif`).

Run with:
    uv run --with pillow python scripts/render_readme_hero.py
"""

from __future__ import annotations

import base64
import io
import itertools
import math
from pathlib import Path

from PIL import Image  # type: ignore[import-not-found]
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = REPO_ROOT / "docs" / "brand"
FONT_DIR = BRAND_DIR / "fonts"
OUT_GIF = BRAND_DIR / "png" / "tracewise-readme-hero.gif"

HERO_W = 1000
HERO_H = 280
WORDMARK = "Tracewise"

# Trace centerline waypoints on the 64x64 mark grid (from entry gap to endpoint).
WAYPOINTS: tuple[tuple[float, float], ...] = (
    (22.5, 25.5),
    (10.5, 25.5),
    (10.5, 12.1),
    (53.5, 12.1),
    (53.5, 25.5),
    (32.0, 25.5),
    (32.0, 49.5),
)

MARK_PATH_D = (
    "M 13.00 9.56 H 51.00 A 5.00 5.00 0 0 1 56.00 14.56 V 23.06 "
    "A 5.00 5.00 0 0 1 51.00 28.06 H 34.88 A 0.35 0.35 0 0 0 34.53 28.41 "
    "V 45.16 H 29.47 V 28.06 A 5.06 5.06 0 0 1 34.53 23.00 H 50.44 "
    "A 0.50 0.50 0 0 0 50.94 22.50 V 15.12 A 0.50 0.50 0 0 0 50.44 14.62 "
    "H 13.56 A 0.50 0.50 0 0 0 13.06 15.12 V 22.50 A 0.50 0.50 0 0 0 13.56 23.00 "
    "H 22.53 V 28.06 H 13.00 A 5.00 5.00 0 0 1 8.00 23.06 V 14.56 "
    "A 5.00 5.00 0 0 1 13.00 9.56 Z"
)


def _interpolate_path(t: float) -> tuple[float, float]:
    """Return (x, y) on the 64x64 mark centerline for normalized progress t in [0, 1]."""
    segments: list[tuple[tuple[float, float], tuple[float, float], float]] = []
    total = 0.0
    for a, b in itertools.pairwise(WAYPOINTS):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        segments.append((a, b, length))
        total += length

    target = max(0.0, min(1.0, t)) * total
    acc = 0.0
    for a, b, length in segments:
        if acc + length >= target or length == 0:
            local = (target - acc) / length if length else 1.0
            return a[0] + (b[0] - a[0]) * local, a[1] + (b[1] - a[1]) * local
        acc += length
    return WAYPOINTS[-1]


def _font_face_css() -> str:
    rules: list[str] = []
    for weight, fname in (
        (400, "ibm-plex-sans-latin-400.woff2"),
        (600, "ibm-plex-sans-latin-600.woff2"),
    ):
        fpath = FONT_DIR / fname
        if fpath.is_file():
            b64 = base64.b64encode(fpath.read_bytes()).decode("ascii")
            rules.append(
                "@font-face{font-family:'IBM Plex Sans';font-style:normal;"
                f"font-weight:{weight};"
                f"src:url('data:font/woff2;base64,{b64}') format('woff2');}}"
            )
    return "".join(rules)


def _frame_html(
    font_css: str,
    *,
    dot_x: float,
    dot_y: float,
    visible_letters: int,
    tagline_opacity: float,
    ring_radius: float,
    ring_opacity: float,
) -> str:
    spans = "".join(
        f"<span class='ch' style='opacity:{1 if i < visible_letters else 0}'>{ch}</span>"
        for i, ch in enumerate(WORDMARK)
    )
    ring_svg = (
        f"<circle cx='{dot_x:.2f}' cy='{dot_y:.2f}' r='{ring_radius:.2f}' "
        f"stroke='#B7F36B' stroke-width='1.2' stroke-opacity='{ring_opacity:.2f}' fill='none'/>"
        if ring_opacity > 0.01
        else ""
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        f"{font_css}"
        f"html,body{{margin:0;padding:0;width:{HERO_W}px;height:{HERO_H}px;overflow:hidden;"
        "background:#11161B;color:#F5F4EF;"
        "font-family:'IBM Plex Sans',Inter,ui-sans-serif,system-ui,sans-serif;}}"
        ".hero{width:100%;height:100%;box-sizing:border-box;border:1px solid #2A333C;"
        "display:flex;align-items:center;justify-content:center;padding:0 56px;}"
        ".stack{display:flex;flex-direction:column;align-items:center;gap:18px;}"
        ".lockup{display:flex;align-items:center;gap:28px;}"
        ".mark{width:104px;height:104px;flex-shrink:0;}"
        ".wordmark{font-size:66px;font-weight:600;letter-spacing:-0.025em;line-height:1;"
        "color:#F5F4EF;white-space:nowrap;}"
        ".tagline{margin:0;font-size:21px;font-weight:400;color:#A7B0B8;"
        f"letter-spacing:-0.01em;opacity:{tagline_opacity:.2f};}}"
        "</style></head><body><div class='hero'><div class='stack'>"
        "<div class='lockup'>"
        "<svg class='mark' viewBox='0 0 64 64' fill='none' xmlns='http://www.w3.org/2000/svg'>"
        f"<path fill='#F5F4EF' d='{MARK_PATH_D}'/>"
        f"{ring_svg}"
        f"<circle cx='{dot_x:.2f}' cy='{dot_y:.2f}' r='5.0' fill='#B7F36B'/>"
        "</svg>"
        f"<div class='wordmark'>{spans}</div>"
        "</div>"
        "<p class='tagline'>Find the bugs your test suite doesn't know to look for.</p>"
        "</div></div></body></html>"
    )


def build_hero_gif() -> None:
    """Render frames via headless Chromium and save an optimized animated GIF."""
    font_css = _font_face_css()
    frames: list[Image.Image] = []
    durations: list[int] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": HERO_W, "height": HERO_H}, device_scale_factor=1
            )

            # Phase 1: Lime signal travels along the trace while letters appear (18 frames).
            travel_steps = 18
            for idx in range(travel_steps):
                t = idx / (travel_steps - 1)
                eased = t * t * (3 - 2 * t)
                dx, dy = _interpolate_path(eased)
                letters = min(len(WORDMARK), int(t * (len(WORDMARK) + 1)))
                html_doc = _frame_html(
                    font_css,
                    dot_x=dx,
                    dot_y=dy,
                    visible_letters=letters,
                    tagline_opacity=0.0,
                    ring_radius=5.0,
                    ring_opacity=0.0,
                )
                page.set_content(html_doc)
                png_bytes = page.screenshot(type="png")
                frames.append(Image.open(io.BytesIO(png_bytes)).convert("RGB"))
                durations.append(75)

            # Phase 2: Endpoint lock pulse + tagline fade-in (6 frames).
            for idx in range(6):
                p = (idx + 1) / 6
                html_doc = _frame_html(
                    font_css,
                    dot_x=32.0,
                    dot_y=49.5,
                    visible_letters=len(WORDMARK),
                    tagline_opacity=p,
                    ring_radius=5.0 + 4.5 * p,
                    ring_opacity=max(0.0, 0.85 * (1.0 - p)),
                )
                page.set_content(html_doc)
                png_bytes = page.screenshot(type="png")
                frames.append(Image.open(io.BytesIO(png_bytes)).convert("RGB"))
                durations.append(90)

            # Phase 3: Clean settled hold frame (3.2 seconds).
            settled_html = _frame_html(
                font_css,
                dot_x=32.0,
                dot_y=49.5,
                visible_letters=len(WORDMARK),
                tagline_opacity=1.0,
                ring_radius=5.0,
                ring_opacity=0.0,
            )
            page.set_content(settled_html)
            settled_bytes = page.screenshot(type="png")
            frames.append(Image.open(io.BytesIO(settled_bytes)).convert("RGB"))
            durations.append(3200)
        finally:
            browser.close()

    OUT_GIF.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        OUT_GIF,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Saved {OUT_GIF} ({OUT_GIF.stat().st_size} bytes, {len(frames)} frames)")


if __name__ == "__main__":
    build_hero_gif()
