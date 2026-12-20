// Browser tests for the GitHub Pages version (docs/HOSTING.md): the built files on a server that
// behaves like GitHub Pages, with the Python engine running in the browser. No API is started.
// Run: npm run build:pages && npm run e2e:pages
import { defineConfig, devices } from "@playwright/test";

const base = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export default defineConfig({
  testDir: "./e2e-pages",
  timeout: 120_000,
  expect: { timeout: 60_000 }, // the engine starts in the browser first
  reporter: [["list"]],
  use: { baseURL: `http://localhost:3300${base}/`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: { command: "node e2e-pages/server.mjs", url: `http://localhost:3300${base}/`, reuseExistingServer: false },
});
