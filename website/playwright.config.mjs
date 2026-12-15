import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 30_000,
  retries: 0,
  use: {
    baseURL: "http://127.0.0.1:4399",
    headless: true,
  },
  webServer: {
    command: "node scripts/serve-dist.mjs --port 4399",
    url: "http://127.0.0.1:4399",
    reuseExistingServer: false,
    timeout: 30_000,
    env: {
      ...process.env,
      TRACEWISE_DEV_MEMORY_STORE: "1",
    },
  },
});
