import sitemap from "@astrojs/sitemap";
import { defineConfig } from "astro/config";

function resolveSiteUrl() {
  const candidates = [
    process.env.SITE_URL,
    process.env.VERCEL_PROJECT_PRODUCTION_URL,
    process.env.VERCEL_URL,
    "https://tracewise.vercel.app",
  ];

  for (const raw of candidates) {
    const cleaned = (raw || "").trim().replace(/^["']|["']$/g, "");
    if (!cleaned) continue;
    const withScheme = /^https?:\/\//i.test(cleaned) ? cleaned : `https://${cleaned}`;
    try {
      return new URL(withScheme).toString().replace(/\/$/, "");
    } catch {
      // Ignore malformed candidate and fall through to next URL.
    }
  }

  return "https://tracewise.vercel.app";
}

export default defineConfig({
  site: resolveSiteUrl(),
  output: "static",
  trailingSlash: "never",
  integrations: [
    sitemap({
      filter: (page) => !page.endsWith("/404") && !page.endsWith("/404/"),
    }),
  ],
});
