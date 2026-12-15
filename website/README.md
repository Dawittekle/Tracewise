# Tracewise Marketing Website

Static Astro marketing site + serverless Signal Spin counter for [Tracewise](https://github.com/Dawittekle/Tracewise), kept separate from the Python CLI package and ready to deploy on Vercel.

## Local Development

```bash
cd website
npm install
npm run dev
```

`predev` and `prebuild` automatically synchronize canonical logos, PNGs, and IBM Plex fonts from `../docs/brand/` via `scripts/sync-brand-assets.mjs`.

## Verification

```bash
npm run check:brand   # Verify synced assets match ../docs/brand/ by SHA-256
npm run check         # Astro & TypeScript diagnostics
npm run build         # Build static output into dist/
npx playwright install chromium
npm run test:e2e      # Responsive, accessibility, footer canvas, API persistence & SEO checks
```

## Deploy to Vercel

1. **Import project** in the [Vercel Dashboard](https://vercel.com/new) pointing to `Dawittekle/Tracewise`.
2. **Root Directory:** set to `website` under **Project Settings → General → Root Directory** (`vercel.json` pre-configures Astro framework preset, `npm ci`, `npm run build`, and `dist`).
3. **Environment Variable (Optional):** set `SITE_URL` (e.g. `https://tracewise.dev`) for canonical `<link>`, `robots.txt`, and `sitemap-index.xml`.
4. **Global Persistent Footer Counter (`signal spins`):**
   - In your Vercel project dashboard, open **Storage → Marketplace → Upstash Redis** (or run `vercel integration add upstash`) and connect a free Upstash Redis store.
   - Vercel automatically injects `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` (`api/signal-spins.js` also supports `KV_REST_API_URL` / `KV_REST_API_TOKEN`), so footer spins are shared globally across all visitors and survive reloads/sessions.
   - If Redis is not connected yet, `/api/signal-spins` returns `{ persistent: false }` cleanly and falls back to per-browser `localStorage` without errors.
5. **Deploy:** push to `main` (Vercel automatic Git deploys) or run `vercel --prod` from `website/`.
