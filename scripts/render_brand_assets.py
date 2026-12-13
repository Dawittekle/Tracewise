"""Render production PNG brand assets from canonical SVGs using Playwright Chromium."""

from __future__ import annotations

import argparse
import base64
import html
import struct
import tempfile
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = REPO_ROOT / "docs" / "brand"
SVG_DIR = BRAND_DIR / "svg"
PNG_DIR = BRAND_DIR / "png"
FONT_DIR = BRAND_DIR / "fonts"
SOURCE_PNG = BRAND_DIR / "source" / "full_size.png"

MARK_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256, 512)


def _font_face_css() -> str:
    """Return @font-face declarations backed by local IBM Plex WOFF2 files."""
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


def _decode_rgba_alpha_mask(
    png_bytes: bytes, *, threshold: int = 128
) -> tuple[int, int, bytearray]:
    """Decode a non-interlaced 8-bit RGBA PNG into a binary alpha mask."""
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Input is not a valid PNG file.")

    pos = 8
    idat = bytearray()
    width = height = 0
    color_type = bit_depth = interlace = -1

    while pos < len(png_bytes):
        length, ctype = struct.unpack(">I4s", png_bytes[pos : pos + 8])
        chunk = png_bytes[pos + 8 : pos + 8 + length]
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        pos += 12 + length

    if (bit_depth, color_type, interlace) != (8, 6, 0):
        raise ValueError(f"Unsupported PNG format: depth={bit_depth}, type={color_type}")

    raw = zlib.decompress(bytes(idat))
    stride = width * 4 + 1
    pixels = bytearray(width * height * 4)
    mask = bytearray(width * height)

    for y in range(height):
        row_start = y * stride
        ftype = raw[row_start]
        row = raw[row_start + 1 : row_start + stride]
        out_off = y * width * 4
        prev_off = (y - 1) * width * 4

        if ftype == 0:
            pixels[out_off : out_off + width * 4] = row
        elif ftype == 1:
            for i in range(width * 4):
                left = pixels[out_off + i - 4] if i >= 4 else 0
                pixels[out_off + i] = (row[i] + left) & 0xFF
        elif ftype == 2:
            for i in range(width * 4):
                up = pixels[prev_off + i] if y > 0 else 0
                pixels[out_off + i] = (row[i] + up) & 0xFF
        elif ftype == 3:
            for i in range(width * 4):
                left = pixels[out_off + i - 4] if i >= 4 else 0
                up = pixels[prev_off + i] if y > 0 else 0
                pixels[out_off + i] = (row[i] + ((left + up) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(width * 4):
                a = pixels[out_off + i - 4] if i >= 4 else 0
                b = pixels[prev_off + i] if y > 0 else 0
                c = pixels[prev_off + i - 4] if (y > 0 and i >= 4) else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                pixels[out_off + i] = (row[i] + pr) & 0xFF
        else:
            raise ValueError(f"Unsupported PNG filter type {ftype}")

        row_mask_off = y * width
        for x in range(width):
            if pixels[out_off + x * 4 + 3] >= threshold:
                mask[row_mask_off + x] = 1

    return width, height, mask


def render_all(*, verify_iou: bool = False) -> float | None:
    """Render all standard mark and horizontal lockup PNGs from canonical SVGs."""
    mark_svg = SVG_DIR / "tracewise-mark.svg"
    lockup_svg = SVG_DIR / "tracewise-lockup-horizontal.svg"
    lockup_rev_svg = SVG_DIR / "tracewise-lockup-horizontal-reversed.svg"
    font_css = _font_face_css()

    # Reuse one browser instance for speed across all raster exports.
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:

            def _render_with_browser(svg_file: Path, dest: Path, w: int, h: int) -> None:
                svg_text = svg_file.read_text(encoding="utf-8")
                title = html.escape(svg_file.name)
                doc = (
                    f"<!doctype html><html><head><meta charset='utf-8'><title>{title}</title>"
                    f"<style>{font_css}html,body{{margin:0;padding:0;background:transparent;"
                    f"overflow:hidden;width:{w}px;height:{h}px;}}"
                    f"svg{{display:block;width:{w}px;height:{h}px;"
                    "shape-rendering:geometricPrecision;}"
                    f"</style></head><body>{svg_text}</body></html>"
                )
                dest.parent.mkdir(parents=True, exist_ok=True)
                page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
                try:
                    page.set_content(doc)
                    page.screenshot(path=str(dest), type="png", omit_background=True)
                finally:
                    page.close()

            for size in MARK_SIZES:
                _render_with_browser(mark_svg, PNG_DIR / f"tracewise-mark-{size}.png", size, size)

            _render_with_browser(lockup_svg, PNG_DIR / "tracewise-lockup-horizontal.png", 528, 128)
            _render_with_browser(
                lockup_rev_svg, PNG_DIR / "tracewise-lockup-horizontal-reversed.png", 528, 128
            )

            # Render compact rounded-card README header PNG legible on both light & dark themes.
            rev_lockup_text = lockup_rev_svg.read_text(encoding="utf-8")
            readme_doc = (
                "<!doctype html><html><head><meta charset='utf-8'>"
                f"<style>{font_css}html,body{{margin:0;padding:0;width:480px;height:120px;"
                "background:transparent;display:flex;align-items:center;justify-content:center;}"
                ".pill{width:476px;height:116px;background:#11161B;border:1px solid #36414B;"
                "border-radius:12px;display:flex;align-items:center;justify-content:center;"
                "padding:14px 28px;box-sizing:border-box;}"
                ".pill svg{display:block;width:360px;height:88px;"
                "shape-rendering:geometricPrecision;}"
                "</style></head><body>"
                f"<div class='pill'>{rev_lockup_text}</div>"
                "</body></html>"
            )
            readme_page = browser.new_page(
                viewport={"width": 480, "height": 120}, device_scale_factor=1
            )
            try:
                readme_page.set_content(readme_doc)
                readme_page.screenshot(
                    path=str(PNG_DIR / "tracewise-readme-header.png"),
                    type="png",
                    omit_background=True,
                )
            finally:
                readme_page.close()

            # Render 1280x640 GitHub social preview on solid Deep Ink (#11161B) canvas.
            social_doc = (
                "<!doctype html><html><head><meta charset='utf-8'>"
                f"<style>{font_css}html,body{{margin:0;padding:0;width:1280px;height:640px;"
                "background:#11161B;color:#F5F4EF;display:flex;flex-direction:column;"
                "align-items:center;justify-content:center;gap:28px;"
                "font-family:'IBM Plex Sans',Inter,ui-sans-serif,system-ui,sans-serif;}"
                ".lockup svg{display:block;width:660px;height:160px;}"
                ".tagline{margin:0;font-size:32px;font-weight:400;color:#A7B0B8;"
                "letter-spacing:-0.01em;text-align:center;max-width:960px;}"
                "</style></head><body>"
                f"<div class='lockup'>{rev_lockup_text}</div>"
                "<p class='tagline'>Find the bugs your test suite doesn't know to look for.</p>"
                "</body></html>"
            )
            social_page = browser.new_page(
                viewport={"width": 1280, "height": 640}, device_scale_factor=1
            )
            try:
                social_page.set_content(social_doc)
                social_page.screenshot(
                    path=str(PNG_DIR / "tracewise-social-preview.png"),
                    type="png",
                    omit_background=False,
                )
            finally:
                social_page.close()

            if not verify_iou:
                return None

            with tempfile.TemporaryDirectory() as tmpdir:
                probe_png = Path(tmpdir) / "probe_2048.png"
                _render_with_browser(mark_svg, probe_png, 2048, 2048)
                w1, h1, m_src = _decode_rgba_alpha_mask(SOURCE_PNG.read_bytes(), threshold=128)
                w2, h2, m_svg = _decode_rgba_alpha_mask(probe_png.read_bytes(), threshold=128)
                if (w1, h1) != (w2, h2):
                    raise RuntimeError(f"Dimension mismatch: {(w1, h1)} vs {(w2, h2)}")
                inter = sum(1 for a, b in zip(m_src, m_svg, strict=True) if a and b)
                union = sum(1 for a, b in zip(m_src, m_svg, strict=True) if a or b)
                return inter / union if union else 0.0
        finally:
            browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-iou",
        action="store_true",
        help="Compare 2048x2048 rendered SVG mask against docs/brand/source/full_size.png.",
    )
    args = parser.parse_args()
    iou = render_all(verify_iou=args.verify_iou)
    print(f"Rendered {len(MARK_SIZES)} mark PNGs and 2 horizontal lockup PNGs into {PNG_DIR}")
    if iou is not None:
        print(f"Silhouette IoU vs full_size.png: {iou:.4f}")


if __name__ == "__main__":
    main()
