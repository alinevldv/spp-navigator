// Browser tests for the web app (PLAN.md step 24). Run: npm run e2e
// Starts its own API (a temporary database file, port 8100; an in-memory one has a single shared
// connection, on which two tests working at the same moment can collide) and web dev server (port 3100), so it never
// touches your data or the servers you have open.
import { defineConfig, devices } from "@playwright/test";

const python = process.env.PYTHON ?? ".venv/bin/python"; // relative to the project root (the command cds there)

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:3100",
    trace: "retain-on-failure",
    // Tests start as a returning, signed-in user, so neither the sign-in window nor the first-visit tour
    // covers the page under test. e2e/tour.spec.ts and e2e/signin.spec.ts test those themselves.
    storageState: {
      cookies: [],
      origins: [{ origin: "http://localhost:3100", localStorage: [
        { name: "spp-navigator-tour-done", value: "e2e" },
        { name: "spp-navigator-signed-in", value: "test" }, // signed in with "I'm here to test" (step 41)
      ] }],
    },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `cd .. && SPP_DB_URL=sqlite:///$(mktemp -d)/e2e.sqlite SPP_CORS_ORIGINS=http://localhost:3100 ${python} -m uvicorn api.main:create_app --factory --port 8100`,
      url: "http://localhost:8100/health",
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: "NEXT_DIST_DIR=.next-e2e NEXT_PUBLIC_API_URL=http://localhost:8100 NEXT_TELEMETRY_DISABLED=1 npx next dev --port 3100",
      url: "http://localhost:3100",
      timeout: 180_000,
      reuseExistingServer: false,
    },
  ],
});
