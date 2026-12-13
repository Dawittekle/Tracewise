# Tracewise Brand Asset Library

`docs/brand/` is Tracewise's canonical, public brand asset library and single source of truth for contributors, documentation, CLI identity, offline HTML reports, and repository previews.

## Directory Structure

### `source/` — Original Reference Material (Do Not Modify)
- [`source/full_size.png`](source/full_size.png) — Original approved `2048×2048` RGBA source mark. Retained unchanged as the silhouette reference.
- [`source/direction.png`](source/direction.png) — Original `316×501` brand-direction study sheet retained as historical reference.

> **Source vs. Production:** Files in `source/` are archival reference inputs. Do **not** embed `source/full_size.png` in HTML reports, READMEs, or CLI output; use the optimized assets in `svg/` and `png/`.

### `svg/` — Canonical Vector Production Assets
- [`svg/tracewise-mark.svg`](svg/tracewise-mark.svg) — Primary color symbol (`#11161B` route + `#B7F36B` endpoint) for Warm Paper (`#F5F4EF`) and light surfaces.
- [`svg/tracewise-mark-reversed.svg`](svg/tracewise-mark-reversed.svg) — Reversed color symbol (`#F5F4EF` route + `#B7F36B` endpoint) for Deep Ink (`#11161B`) and dark surfaces.
- [`svg/tracewise-mark-monochrome.svg`](svg/tracewise-mark-monochrome.svg) — Single-ink dark symbol (`#11161B`) for monochrome light contexts.
- [`svg/tracewise-mark-monochrome-light.svg`](svg/tracewise-mark-monochrome-light.svg) — Single-ink light symbol (`#F5F4EF`) for monochrome dark contexts.
- [`svg/tracewise-lockup-horizontal.svg`](svg/tracewise-lockup-horizontal.svg) — Primary symbol + `Tracewise` horizontal wordmark for light surfaces.
- [`svg/tracewise-lockup-horizontal-reversed.svg`](svg/tracewise-lockup-horizontal-reversed.svg) — Reversed symbol + `Tracewise` horizontal wordmark for dark surfaces.

*(A stacked lockup variant is intentionally deferred until a concrete layout requires it.)*

### `png/` — Standard Transparent Raster Exports
Generated deterministically from `svg/` using `uv run python scripts/render_brand_assets.py --verify-iou`:
- Standalone mark exports: `tracewise-mark-{16,24,32,48,64,128,256,512}.png` (transparent RGBA).
- Horizontal lockup & hero exports: `tracewise-lockup-horizontal.png`, `tracewise-lockup-horizontal-reversed.png` (`528×128` transparent RGBA), `tracewise-readme-header.png` (`480×120` Deep Ink card), and `tracewise-readme-hero.gif` (`1000×280` animated hero banner referenced in `README.md`).
- GitHub social preview: [`png/tracewise-social-preview.png`](png/tracewise-social-preview.png) (`1280×640`, solid `#11161B` background, `< 1 MB`). Upload in GitHub **Settings → General → Social preview**.

### `fonts/` — Bundled Offline Report Typography
- Subsetted Latin WOFF2 weights (`400`, `600`) for **IBM Plex Sans** and **IBM Plex Mono**, accompanied by [`fonts/OFL-1.1.txt`](fonts/OFL-1.1.txt) and [`fonts/NOTICES.md`](fonts/NOTICES.md), synced into `src/tracewise/reporting/assets/fonts/` for offline HTML reports.

### Documentation
- [`BRAND_GUIDE.md`](BRAND_GUIDE.md) — Construction geometry, clear space, minimum sizes, color tokens, WCAG 2.2 AA contrast ratios, typography, and incorrect usage rules.

## Governance Rules for Contributors

1. **No unauthorized edits:** Contributors must **not** alter logo geometry, color tokens, lockup proportions, or brand typography without explicit maintainer approval.
2. **Keep `source/` untouched:** Never overwrite, re-compress, or delete `source/full_size.png` or `source/direction.png`.
3. **Static & trusted SVGs only:** Production SVGs must remain static (`<path>`, `<circle>`, `<text>`, `<title>`) with zero `<script>`, `on*` event handlers, `<foreignObject>`, embedded raster `<image>` tags, or external URLs.
4. **No private files here:** Keep internal maintainer notes and private planning documents in ignored `mydocs/`, never in `docs/brand/`.
5. **Verify changes with tests:** After any maintainer-approved SVG update, regenerate PNGs (`uv run python scripts/render_brand_assets.py --verify-iou`) and run `uv run pytest tests/unit/test_brand_assets.py`.
