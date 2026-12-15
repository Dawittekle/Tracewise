import { expect, test } from "@playwright/test";

const VIEWPORTS = [
  { name: "desktop", width: 1440, height: 900 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "mobile", width: 390, height: 844 },
];

for (const vp of VIEWPORTS) {
  test(`renders minimalist light landing page cleanly on ${vp.name}`, async ({ page }) => {
    const consoleErrors = [];
    const pageErrors = [];
    const failedResponses = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(String(err)));
    page.on("response", (res) => {
      if (res.status() >= 400) failedResponses.push(`${res.status()} ${res.url()}`);
    });

    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.goto("/", { waitUntil: "networkidle" });

    // Confirm light background polarity on body
    const bodyBg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    expect(bodyBg).toBe("rgb(255, 255, 255)");

    // Zero horizontal overflow
    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(hasOverflow).toBe(false);

    // Core landmarks & monotonic headings
    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.locator("header")).toHaveCount(1);
    await expect(page.locator("main")).toHaveCount(1);
    await expect(page.locator("footer")).toHaveCount(1);
    await expect(page.locator("a.skip-link")).toHaveCount(1);

    const headingLevels = await page.evaluate(() =>
      Array.from(document.querySelectorAll("h1,h2,h3,h4,h5,h6")).map((el) =>
        Number.parseInt(el.tagName.slice(1), 10)
      )
    );
    for (let i = 1; i < headingLevels.length; i++) {
      expect(headingLevels[i] - headingLevels[i - 1]).toBeLessThanOrEqual(1);
    }

    // Hero product frame tabs (Findings Report -> CLI Session)
    await expect(page.locator("#hero-panel-report")).toBeVisible();
    await page.click("#hero-tab-cli");
    await expect(page.locator("#hero-panel-cli")).toBeVisible();
    await expect(page.locator("#hero-panel-report")).toBeHidden();

    // Quickstart tabs
    await page.click("#qs-tab-byok");
    await expect(page.locator("#qs-panel-byok")).toBeVisible();

    // FAQ accordion
    const firstFaq = page.locator(".faq-item").first();
    await firstFaq.locator("summary").click();
    await expect(firstFaq).toHaveAttribute("open", "");

    // Mobile drawer (< 640px)
    if (vp.width < 640) {
      await page.click(".menu-toggle");
      await expect(page.locator("#mobile-nav")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.locator("#mobile-nav")).toBeHidden();
    }

    // Signature footer Trace Matrix canvas
    const wordmarkStage = page.locator(".wordmark-stage");
    await wordmarkStage.scrollIntoViewIfNeeded();
    await page.waitForTimeout(350);
    await expect(wordmarkStage).toHaveAttribute("data-canvas-active", "true");

    const paintedPixels = await page.evaluate(() => {
      const c = document.querySelector(".wordmark-canvas");
      if (!(c instanceof HTMLCanvasElement)) return 0;
      const ctx = c.getContext("2d");
      if (!ctx) return 0;
      const data = ctx.getImageData(0, 0, c.width, c.height).data;
      let hits = 0;
      for (let i = 3; i < data.length; i += 4) {
        if (data[i] > 20) hits++;
        if (hits > 50) break;
      }
      return hits;
    });
    expect(paintedPixels).toBeGreaterThan(50);

    if (vp.name === "desktop") {
      const box = await page.locator(".wordmark-box").boundingBox();
      if (box) {
        const hoverX = box.x + box.width * 0.56;
        const hoverY = box.y + box.height * 0.25;
        await page.mouse.move(hoverX, hoverY, { steps: 6 });
        await page.waitForTimeout(180);
        const blowerOpacity = await page.evaluate(() => {
          const el = document.querySelector(".blower-cursor");
          return el ? Number.parseFloat(getComputedStyle(el).opacity) : 0;
        });
        expect(blowerOpacity).toBeGreaterThan(0.9);
        await page.mouse.click(hoverX, hoverY);
        await page.waitForTimeout(250);
      }
    }

    if (vp.name === "mobile") {
      const smallTargets = await page.evaluate(() => {
        const selectors = [".frame-tab", ".qs-tab", ".copy-btn", ".footer-link", ".faq-q"];
        const bad = [];
        for (const sel of selectors) {
          for (const el of document.querySelectorAll(sel)) {
            const r = el.getBoundingClientRect();
            if (r.width > 0 && r.height > 0 && r.height < 43.5) {
              bad.push([sel, r.height]);
            }
          }
        }
        return bad;
      });
      expect(smallTargets).toEqual([]);
    }

    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
    expect(failedResponses).toEqual([]);
  });
}

test("exposes valid SEO metadata, robots.txt, sitemap, 404, and reduced-motion fallback", async ({
  page,
  request,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/", { waitUntil: "networkidle" });

  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", /^https?:\/\//);
  await expect(page.locator('meta[property="og:image"]')).toHaveAttribute(
    "content",
    /tracewise-social-preview\.png$/
  );

  const jsonLdText = await page.locator('script[type="application/ld+json"]').textContent();
  const ld = JSON.parse(jsonLdText || "{}");
  expect(ld["@type"]).toBe("SoftwareApplication");
  expect(ld.name).toBe("Tracewise");

  await page.locator(".wordmark-stage").scrollIntoViewIfNeeded();
  await page.waitForTimeout(150);
  await expect(page.locator(".wordmark-stage")).toHaveAttribute("data-canvas-active", "false");
  const hiddenReveals = await page.evaluate(
    () =>
      Array.from(document.querySelectorAll("[data-reveal]")).filter(
        (el) => Number.parseFloat(getComputedStyle(el).opacity) < 0.99
      ).length
  );
  expect(hiddenReveals).toBe(0);

  const robots = await request.get("/robots.txt");
  expect(robots.status()).toBe(200);
  expect(await robots.text()).toContain("Sitemap:");

  const sitemapIdx = await request.get("/sitemap-index.xml");
  expect(sitemapIdx.status()).toBe(200);

  const page404 = await page.goto("/this-route-does-not-exist", { waitUntil: "networkidle" });
  expect(page404?.status()).toBe(404);
  await expect(page.locator("h1")).toContainText("Route not found");
});

test("persists footer signal spins via /api/signal-spins across fresh sessions", async ({
  browser,
  request,
}) => {
  const initialRes = await request.get("/api/signal-spins");
  expect(initialRes.status()).toBe(200);
  const initialJson = await initialRes.json();
  expect(initialJson.persistent).toBe(true);

  const postRes = await request.post("/api/signal-spins", { data: { spins: 4 } });
  expect(postRes.status()).toBe(200);
  const postJson = await postRes.json();
  expect(postJson.spins).toBe(initialJson.spins + 4);

  const badRes = await request.post("/api/signal-spins", { data: { spins: 999 } });
  expect(badRes.status()).toBe(400);

  // Fresh incognito context (empty localStorage/cookies) must still render persisted count
  const freshContext = await browser.newContext();
  const freshPage = await freshContext.newPage();
  await freshPage.goto("/", { waitUntil: "networkidle" });
  await freshPage.locator(".wordmark-stage").scrollIntoViewIfNeeded();
  await expect(freshPage.locator(".spin-counter")).toHaveAttribute("data-visible", "true");
  await expect(freshPage.locator(".spin-counter .spin-value")).toContainText(
    String(postJson.spins)
  );
  await freshContext.close();
});
