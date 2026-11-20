// Step 41: opening the site shows a sign-in window; "I'm here to test" needs no credentials.
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.use({ storageState: { cookies: [], origins: [] }, viewport: { width: 1440, height: 900 } }); // a brand-new visitor

test("the sign-in window comes first; 'I'm here to test' opens the app and the tour", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Sign in" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Sections" })).toHaveCount(0); // nothing behind it yet
  await expect(page.getByRole("button", { name: "Sign in with your company account" })).toBeDisabled();
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  expect(result.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);

  await page.getByRole("button", { name: "I'm here to test" }).click();
  await expect(page.getByRole("dialog")).toContainText("Welcome to SPP Navigator"); // the first-visit tour
  await page.getByRole("button", { name: "Skip tour" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /Portfolio/ })).toBeVisible();
  await expect(page.getByLabel("Your name (for edits and sign-offs)")).toHaveValue("Test user");

  await page.reload(); // remembered
  await expect(page.getByRole("heading", { level: 1, name: /Portfolio/ })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Sign in" })).toBeVisible();
});

test("a supplier's link opens without signing in", async ({ page, request }) => {
  const sent = await (await request.post("http://localhost:8100/datasets/1/suppliers/S12/send", { data: { user: "E2E" } })).json();
  await page.goto(new URL(sent.link).pathname);
  await expect(page.getByRole("heading", { level: 1, name: /Confirm your supply data/ })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Sections" })).toHaveCount(0); // no company menu
});

// Step 52: signing in as a demo person; their roles decide what they may change.
test("signed in as S. Novak (Supply Chain), the oversight review is refused in plain words", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Sign in as S\. Novak, Supply Chain/ }).click();
  await page.getByRole("button", { name: "Skip tour" }).click();
  await expect(page.getByText("Signed in as")).toContainText("S. Novak");
  await expect(page.getByLabel("Your roles")).toContainText("Supply Chain");
  await expect(page.getByLabel("Your name (for edits and sign-offs)")).toHaveCount(0); // a person's name is fixed

  await page.goto("/oversight");
  await page.getByRole("button", { name: "I have reviewed this summary" }).click();
  await expect(page.getByRole("status")).toHaveText("Only the Senior management can do this.");

  await page.goto("/people");
  await expect(page.getByLabel("S. Novak: Supply Chain")).toBeChecked();
  await expect(page.getByLabel("S. Novak: Supply Chain")).toBeDisabled(); // only the Administrator changes roles
});

test("signed in as M. Berg (Senior management), the oversight review is recorded", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Sign in as M\. Berg/ }).click();
  await page.getByRole("button", { name: "Skip tour" }).click();
  await page.goto("/oversight");
  await page.getByRole("button", { name: "I have reviewed this summary" }).click();
  await expect(page.getByRole("status")).toHaveText("Your review is recorded.");
  await expect(page.getByText(/Last reviewed by M\. Berg/)).toBeVisible();
});
