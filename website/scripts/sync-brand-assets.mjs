#!/usr/bin/env node
/**
 * Synchronize canonical public brand assets from ../docs/brand/ into website/public/.
 * Never copies docs/brand/source/full_size.png or private mydocs/ files.
 *
 * Usage:
 *   node scripts/sync-brand-assets.mjs           # copy/update files
 *   node scripts/sync-brand-assets.mjs --check   # fail if missing or SHA-256 differs
 */

import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WEBSITE_ROOT = path.resolve(__dirname, "..");
const DOCS_BRAND_ROOT = path.resolve(WEBSITE_ROOT, "..", "docs", "brand");

const ASSET_MAP = [
  ["svg/tracewise-mark.svg", "public/brand/tracewise-mark.svg"],
  ["svg/tracewise-mark-reversed.svg", "public/brand/tracewise-mark-reversed.svg"],
  ["svg/tracewise-lockup-horizontal.svg", "public/brand/tracewise-lockup-horizontal.svg"],
  [
    "svg/tracewise-lockup-horizontal-reversed.svg",
    "public/brand/tracewise-lockup-horizontal-reversed.svg",
  ],
  ["png/tracewise-mark-16.png", "public/brand/tracewise-mark-16.png"],
  ["png/tracewise-mark-32.png", "public/brand/tracewise-mark-32.png"],
  ["png/tracewise-mark-48.png", "public/brand/tracewise-mark-48.png"],
  ["png/tracewise-mark-128.png", "public/brand/tracewise-mark-128.png"],
  ["png/tracewise-mark-256.png", "public/brand/tracewise-mark-256.png"],
  ["png/tracewise-social-preview.png", "public/brand/tracewise-social-preview.png"],
  ["fonts/ibm-plex-sans-latin-400.woff2", "public/fonts/ibm-plex-sans-latin-400.woff2"],
  ["fonts/ibm-plex-sans-latin-600.woff2", "public/fonts/ibm-plex-sans-latin-600.woff2"],
  ["fonts/ibm-plex-mono-latin-400.woff2", "public/fonts/ibm-plex-mono-latin-400.woff2"],
  ["fonts/ibm-plex-mono-latin-600.woff2", "public/fonts/ibm-plex-mono-latin-600.woff2"],
  ["fonts/OFL-1.1.txt", "public/fonts/OFL-1.1.txt"],
  ["fonts/NOTICES.md", "public/fonts/NOTICES.md"],
];

function sha256File(filePath) {
  return createHash("sha256").update(readFileSync(filePath)).digest("hex");
}

const checkMode = process.argv.includes("--check");

if (!existsSync(DOCS_BRAND_ROOT)) {
  if (checkMode) {
    console.error(`Brand source directory not found: ${DOCS_BRAND_ROOT}`);
    process.exit(1);
  }
  const allPresent = ASSET_MAP.every(([, destRel]) => existsSync(path.join(WEBSITE_ROOT, destRel)));
  if (allPresent) {
    console.log("Brand source directory absent; using pre-synced public/ assets.");
    process.exit(0);
  }
  console.error(`Missing brand source directory (${DOCS_BRAND_ROOT}) and synced assets.`);
  process.exit(1);
}

let mismatchCount = 0;
let copiedCount = 0;

for (const [srcRel, destRel] of ASSET_MAP) {
  const srcPath = path.join(DOCS_BRAND_ROOT, srcRel);
  const destPath = path.join(WEBSITE_ROOT, destRel);

  if (!existsSync(srcPath)) {
    console.error(`Missing canonical brand asset: ${srcPath}`);
    mismatchCount += 1;
    continue;
  }

  const destExists = existsSync(destPath);
  const inSync = destExists && sha256File(srcPath) === sha256File(destPath);

  if (checkMode) {
    if (!inSync) {
      console.error(`Out of sync: ${destRel} (run \`npm run sync-brand\`)`);
      mismatchCount += 1;
    }
  } else if (!inSync) {
    mkdirSync(path.dirname(destPath), { recursive: true });
    copyFileSync(srcPath, destPath);
    copiedCount += 1;
  }
}

if (checkMode) {
  if (mismatchCount > 0) {
    console.error(`Brand asset verification failed (${mismatchCount} issue(s)).`);
    process.exit(1);
  }
  console.log(`Verified ${ASSET_MAP.length} canonical brand assets match docs/brand/.`);
} else if (mismatchCount > 0) {
  process.exit(1);
} else {
  console.log(
    `Brand sync complete (${copiedCount} updated, ${ASSET_MAP.length} total tracked assets).`
  );
}
