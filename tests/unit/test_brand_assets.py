"""Unit tests validating the public Tracewise brand asset library and contrast rules."""

from __future__ import annotations

import hashlib
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BRAND_DIR = REPO_ROOT / "docs" / "brand"
SOURCE_DIR = BRAND_DIR / "source"
SVG_DIR = BRAND_DIR / "svg"
PNG_DIR = BRAND_DIR / "png"

FULL_SIZE_SHA256 = "2e3b8fdf23fc6daf5d18f93254b799451a87501ff57f9ea25b66e6b1b8df20d6"
EXPECTED_SVGS = (
    "tracewise-mark.svg",
    "tracewise-mark-reversed.svg",
    "tracewise-mark-monochrome.svg",
    "tracewise-mark-monochrome-light.svg",
    "tracewise-lockup-horizontal.svg",
    "tracewise-lockup-horizontal-reversed.svg",
)
MARK_SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def _read_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    length, ctype = struct.unpack(">I4s", data[8:16])
    assert ctype == b"IHDR" and length == 13
    width, height, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", data[16:29])
    return width, height, bit_depth, color_type


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    def _lum(hex_color: str) -> float:
        raw = hex_color.lstrip("#")
        r, g, b = (int(raw[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

        def _channel(val: float) -> float:
            return val / 12.92 if val <= 0.03928 else ((val + 0.055) / 1.055) ** 2.4

        return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)

    l1, l2 = _lum(fg_hex), _lum(bg_hex)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


@pytest.mark.unit
def test_brand_directory_normalization_and_preserved_source() -> None:
    assert BRAND_DIR.is_dir()
    assert not (REPO_ROOT / "docs" / "Brand").exists()

    full_size = SOURCE_DIR / "full_size.png"
    direction = SOURCE_DIR / "direction.png"
    assert full_size.is_file()
    assert direction.is_file()

    digest = hashlib.sha256(full_size.read_bytes()).hexdigest()
    assert digest == FULL_SIZE_SHA256
    w, h, depth, ctype = _read_png_ihdr(full_size)
    assert (w, h, depth, ctype) == (2048, 2048, 8, 6)


@pytest.mark.unit
def test_brand_svgs_are_static_trusted_and_color_standardized() -> None:
    for name in EXPECTED_SVGS:
        svg_path = SVG_DIR / name
        assert svg_path.is_file(), f"Missing SVG asset: {svg_path}"
        text = svg_path.read_text(encoding="utf-8")

        root = ET.fromstring(text)
        assert root.tag.endswith("svg")
        for elem in root.iter():
            local_tag = elem.tag.split("}")[-1].lower()
            assert local_tag not in {"script", "foreignobject", "image", "filter", "iframe"}
            for attr in elem.attrib:
                assert not attr.lower().startswith("on")

        text_without_xmlns = text.replace('xmlns="http://www.w3.org/2000/svg"', "")
        assert not re.search(r"https?://", text_without_xmlns, re.IGNORECASE)
        assert "#B6EF67" not in text.upper()
        if "monochrome" not in name:
            assert "#B7F36B" in text.upper()


@pytest.mark.unit
def test_brand_png_exports_have_exact_dimensions_and_rgba() -> None:
    for size in MARK_SIZES:
        png_path = PNG_DIR / f"tracewise-mark-{size}.png"
        assert png_path.is_file(), f"Missing PNG export: {png_path}"
        w, h, depth, ctype = _read_png_ihdr(png_path)
        assert (w, h, depth, ctype) == (size, size, 8, 6)

    for lockup_png in (
        "tracewise-lockup-horizontal.png",
        "tracewise-lockup-horizontal-reversed.png",
    ):
        path = PNG_DIR / lockup_png
        assert path.is_file(), f"Missing lockup PNG: {path}"
        w, h, depth, ctype = _read_png_ihdr(path)
        assert (w, h, depth, ctype) == (528, 128, 8, 6)

    readme_header = PNG_DIR / "tracewise-readme-header.png"
    assert readme_header.is_file(), f"Missing README header PNG: {readme_header}"
    rw, rh, rdepth, rctype = _read_png_ihdr(readme_header)
    assert (rw, rh, rdepth, rctype) == (480, 120, 8, 6)

    readme_hero = PNG_DIR / "tracewise-readme-hero.gif"
    assert readme_hero.is_file(), f"Missing README hero GIF: {readme_hero}"
    assert readme_hero.read_bytes()[:6] in (b"GIF87a", b"GIF89a")
    assert readme_hero.stat().st_size < 512_000

    social = PNG_DIR / "tracewise-social-preview.png"
    assert social.is_file(), f"Missing social preview PNG: {social}"
    assert social.stat().st_size < 1_048_576
    sw, sh, sdepth, sctype = _read_png_ihdr(social)
    assert (sw, sh, sdepth) == (1280, 640, 8)
    assert sctype in (2, 6)


@pytest.mark.unit
def test_readme_uses_raw_github_lockup_and_preserves_tagline() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    expected_img = (
        "https://raw.githubusercontent.com/Dawittekle/Tracewise/main/"
        "docs/brand/png/tracewise-readme-hero.gif"
    )
    assert expected_img in readme
    assert not readme.lstrip().startswith("# Tracewise")
    assert "Development Approach: Deterministic Core First" not in readme
    assert "Find the bugs your test suite doesn't know to look for." in readme


@pytest.mark.unit
def test_brand_docs_links_and_wcag_contrast_invariants() -> None:
    brand_readme = (BRAND_DIR / "README.md").read_text(encoding="utf-8")
    brand_guide = (BRAND_DIR / "BRAND_GUIDE.md").read_text(encoding="utf-8")
    docs_index = (REPO_ROOT / "docs" / "README.md").read_text(encoding="utf-8")
    contributing = (REPO_ROOT / "docs" / "CONTRIBUTING.md").read_text(encoding="utf-8")

    assert "BRAND_GUIDE.md" in brand_readme
    assert "source/full_size.png" in brand_readme
    assert "Find the bugs your test suite doesn't know to look for." in brand_guide
    assert "brand/README.md" in docs_index
    assert "brand/README.md" in contributing
    assert "mydocs/" not in docs_index

    assert _contrast_ratio("#11161B", "#F5F4EF") >= 4.5
    assert _contrast_ratio("#B7F36B", "#11161B") >= 4.5
    assert _contrast_ratio("#A7B0B8", "#11161B") >= 4.5
    assert _contrast_ratio("#59636D", "#F5F4EF") >= 4.5
    # Verify forbidden light-surface text colors remain below 4.5:1
    assert _contrast_ratio("#B7F36B", "#F5F4EF") < 3.0
    assert _contrast_ratio("#A7B0B8", "#F5F4EF") < 3.0


@pytest.mark.unit
def test_packaged_reporting_assets_stay_synced_with_docs_brand() -> None:
    pkg_assets = REPO_ROOT / "src" / "tracewise" / "reporting" / "assets"
    pkg_fonts = pkg_assets / "fonts"
    docs_fonts = BRAND_DIR / "fonts"

    for svg_name in ("tracewise-mark.svg", "tracewise-mark-reversed.svg"):
        assert (pkg_assets / svg_name).read_bytes() == (SVG_DIR / svg_name).read_bytes()

    expected_font_files = (
        "ibm-plex-sans-latin-400.woff2",
        "ibm-plex-sans-latin-600.woff2",
        "ibm-plex-mono-latin-400.woff2",
        "ibm-plex-mono-latin-600.woff2",
        "OFL-1.1.txt",
        "NOTICES.md",
    )
    for fname in expected_font_files:
        src_file = docs_fonts / fname
        dst_file = pkg_fonts / fname
        assert src_file.is_file(), f"Missing canonical font/notice file: {src_file}"
        assert dst_file.is_file(), f"Missing packaged font/notice file: {dst_file}"
        assert src_file.read_bytes() == dst_file.read_bytes()
        if fname.endswith(".woff2"):
            assert dst_file.read_bytes()[:4] == b"wOF2"
    assert "SIL OPEN FONT LICENSE" in (pkg_fonts / "OFL-1.1.txt").read_text(encoding="utf-8")
