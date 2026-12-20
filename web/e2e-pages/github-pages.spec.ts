import { readFileSync } from "node:fs";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";

// Addresses are relative ("tasks", not "/tasks"), so they stay under the repository's folder.

/** Every page that has its own file. */
const PAGES = [
  "", "tasks", "alerts", "country", "early-warning", "trends", "oversight", "compare", "requests", "crisis",
  "notifications", "checklist", "plan", "export", "plans", "chain-constructor", "supply-map", "dependencies",
  "sub-tier", "stress-test", "risk-events", "what-if", "suppliers", "datasets", "company-data", "import-inbox",
  "data-quality", "edit", "review-triggers", "procedures", "union-list", "people", "compendium", "groups/G04",
];

async function signedIn(context: BrowserContext) {
  await context.addInitScript(() => {
    localStorage.setItem("spp-navigator-tour-done", "e2e");
    localStorage.setItem("spp-navigator-signed-in", "test");
    if (!localStorage.getItem("spp-navigator-settings")) localStorage.setItem("spp-navigator-settings", JSON.stringify({ user: "E. Tester" }));
  });
}

/** Collects what a page must never do: raise an error, or contact another address. */
function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`error: ${e.message}`));
  page.on("request", (r) => {
    if (/^https?:/.test(r.url()) && new URL(r.url()).hostname !== "localhost") problems.push(`outside call: ${r.url()}`);
  });
  return problems;
}

test("a first visitor signs in as a demo person and sees the portfolio", async ({ page }) => {
  const problems = watch(page);
  await page.goto("");
  await expect(page.getByRole("heading", { name: "Starting SPP Navigator" })).toBeVisible();
  await page.getByRole("button", { name: /Sign in as P. Costa/ }).click();
  await page.getByRole("button", { name: "Skip tour" }).click();
  await expect(page.getByRole("heading", { name: "Portfolio dashboard" })).toBeVisible();
  await expect(page.getByText("Metoclopramide")).toBeVisible();
  expect(problems).toEqual([]);
});

test("every page loads its data", async ({ page, context }) => {
  test.setTimeout(400_000);
  await signedIn(context);
  const problems = watch(page);
  for (const path of PAGES) {
    const answer = await page.goto(path);
    expect(answer?.status(), path).toBe(200);
    await expect(page.locator("h1").filter({ hasNotText: "Starting" }).first(), path).toBeVisible();
    await expect(page.getByText(/^Loading/), path).toHaveCount(0);
    await expect(page.locator(".alert.error:not([role=note])").filter({ hasText: /Error|failed|could not/ }), path).toHaveCount(0);
  }
  expect(problems).toEqual([]);
});

test("a change is kept after a reload, seen in another tab, and gone after Start over", async ({ page, context }) => {
  await signedIn(context);
  const names = (p: Page) => p.getByLabel("Dataset", { exact: true }).locator("option");
  await page.goto("datasets");
  await expect(names(page)).toHaveCount(1);
  const other = await context.newPage(); // open before the change, so its copy is out of date
  await other.goto("datasets");
  await expect(names(other)).toHaveCount(1);

  await page.goto("crisis");
  await page.getByRole("button", { name: /rehearsal/i }).first().click();
  await expect(names(page)).toHaveCount(2);

  await page.reload();
  await expect(names(page)).toHaveCount(2);
  await other.getByRole("link", { name: "Plans", exact: true }).click(); // no reload in the other tab
  await other.reload();
  await expect(names(other)).toHaveCount(2);

  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Start over" }).click();
  await expect(names(page)).toHaveCount(1);
});

test("plans and evidence packs are made in the browser", async ({ page, context }) => {
  await signedIn(context);
  await page.goto("export?group=G01");
  const waiting = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download evidence pack" }).click();
  const file = await waiting;
  expect(file.suggestedFilename()).toMatch(/G01.*\.zip$/);
  expect(readFileSync(await file.path()).subarray(0, 2).toString()).toBe("PK");
});

test("a supplier's personal link opens without sign-in", async ({ page, context }) => {
  await signedIn(context);
  await page.goto("suppliers");
  await page.getByRole("button", { name: /^Ask \w+ now$/ }).and(page.locator(":enabled")).first().click();
  await page.getByRole("tab", { name: /Outbox/ }).click();
  await page.getByRole("region", { name: "Outbox" }).getByRole("button").first().click();
  await expect(page.getByText(/\/supplier\//).last()).toBeVisible();
  const link = /http:\S*\/supplier\/[\w-]+/.exec(await page.locator("main").innerText())?.[0];
  expect(link).toContain("/supplier/");
  const answer = await page.goto(link!);
  expect(answer?.status()).toBe(404); // GitHub Pages' page for unknown addresses, which shows the form
  await expect(page.locator(".supplier-main h1")).toBeVisible();
  await expect(page.getByText("Page not found")).toHaveCount(0);
});

test("an unknown address says so", async ({ page, context }) => {
  await signedIn(context);
  await page.goto("no-such-page");
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
});
