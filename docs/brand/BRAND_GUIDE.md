# Tracewise Brand Guide

> **Find the bugs your test suite doesn't know to look for.**

Tracewise is a calm, precise, observant, and quietly technical local-first web application testing CLI. Its visual identity centers on **The Trace Signal**—an open rounded loop (discovery), a central descending stem (controlled execution), and a single Signal Lime endpoint (evidence worth reporting).

---

## 1. The Mark & Construction

- **Canonical grid:** `64 × 64` SVG `viewBox` anchored to [`source/full_size.png`](source/full_size.png).
- **Stroke weight:** `~5.0` units (`~161–162 px` at `2048×2048`).
- **Entry gap:** `~7.5` units between the flat left inner return and the curved right inner elbow.
- **Endpoint node:** Single `10`-unit diameter circle (`r = 5`) centered at `(32, 49.5)`. Keep one endpoint node only; do not repeat dots as decoration.
- **Clear space:** Maintain at least `1 × endpoint diameter` (`10` units on the `64 × 64` grid) of unobstructed breathing room around the symbol on all sides.
- **Minimum sizes:**
  - Standalone symbol: **`16 × 16` px** minimum (verify the open entry gap and lime node remain distinct at `16`, `24`, and `32` px).
  - Horizontal lockup: **`24` px height** (`~100–120` px width) minimum.

---

## 2. Color Tokens & Accessibility (WCAG 2.2 AA)

| Token | Hex | Contrast Reference | Approved Usage |
|---|---|---|---|
| `brand.ink` | `#11161B` | **16.52:1** on `brand.paper` | Primary logo path, primary text on light surfaces, dark report/social background |
| `brand.paper` | `#F5F4EF` | **16.52:1** on `brand.ink` | Default light report canvas, reversed logo path, primary text on dark surfaces |
| `brand.signal` | `#B7F36B` | **13.90:1** on `brand.ink`; **1.19:1** on `brand.paper` | Logo endpoint node, active terminal/report accent **on `#11161B` / `#20272D` only** |
| `neutral.slate` | `#A7B0B8` | **8.27:1** on `brand.ink`; **2.00:1** on `brand.paper` | Borders and structural hairlines on light surfaces; secondary text **on dark surfaces only** |
| `neutral.secondary-light` | `#59636D` | **5.56:1** on `brand.paper` | Secondary text, timestamps, and captions on Warm Paper (`#F5F4EF`) |
| `surface.dark-raised` | `#20272D` | **13.72:1** (`#F5F4EF` text) | Raised cards, headers, and code panels in dark-mode reports |

### Mandatory Contrast & Non-Color Rules

- **Never** use `#B7F36B` (Signal Lime, `1.19:1`) or `#A7B0B8` (Muted Slate, `2.00:1`) for ordinary body text or essential indicators on Warm Paper (`#F5F4EF`).
- **Never** rely on color alone to convey pass/fail, severity, or confidence; always pair color with explicit text labels (`Confirmed`, `Suspected`, `Recommendation`, `Passed`, `Failed`).
- Maintain at least **4.5:1** contrast for normal text, **3:1** for large text, and **3:1** for meaningful UI controls/graphics.

---

## 3. Background & Variant Rules

| Variant | Use On | Do Not Use On |
|---|---|---|
| `tracewise-mark.svg` (`#11161B` + `#B7F36B`) | Warm Paper (`#F5F4EF`), white, light neutral surfaces | Dark ink (`#11161B`) or black surfaces |
| `tracewise-mark-reversed.svg` (`#F5F4EF` + `#B7F36B`) | Deep Ink (`#11161B`), `#20272D`, dark neutral surfaces | Warm Paper or light surfaces |
| `tracewise-mark-monochrome.svg` (`#11161B`) | Monochrome light documents, print headers | Dark surfaces |
| `tracewise-mark-monochrome-light.svg` (`#F5F4EF`) | Monochrome dark documents/overlays | Light surfaces |

---

## 4. Typography & Brand Voice

- **UI / Report sans-serif:** `IBM Plex Sans` (Medium `500` or SemiBold `600` for wordmark and headings; Regular `400` for body), with system fallbacks (`Inter`, `ui-sans-serif`, `system-ui`, `-apple-system`, `"Segoe UI"`, `sans-serif`). Offline HTML reports bundle local IBM Plex WOFF2 subsets with SIL OFL 1.1 notices.
- **Technical / Code monospace:** `IBM Plex Mono` (`ui-monospace`, `SFMono-Regular`, `Menlo`, `Consolas`, `"Liberation Mono"`, `monospace`) for commands, paths, scenario IDs, selectors, hashes, and metrics.
- **Terminals:** The CLI never overrides a user's terminal font settings.
- **Voice:** Use calm, factual, evidence-led labels (`Discovering routes…`, `Validating scenarios…`, `Executing scenario…`, `Evidence captured`, `Finding confirmed`, `Possible issue`, `Recommendation`, `Run completed`). Preserve the distinction between confirmed findings, suspected findings, and recommendations.

---

## 5. Incorrect Usage

Do **not**:
- Stretch, skew, rotate, or crop into the mark's clear space.
- Close or narrow the open entry gap in the lower horizontal loop.
- Recolor the mark path or endpoint node outside the approved tokens (all production SVGs/PNGs standardize on `#B7F36B`, while preserving `source/full_size.png` unchanged).
- Add gradients, neon glows, drop shadows, glassmorphism, decorative background grids, or extra lime dots.
- Embed scripts, external URLs, or `<image>` bitmaps inside brand SVGs.
