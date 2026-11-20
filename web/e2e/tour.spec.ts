// Step 29: the training tour opens on the first visit, walks through the app and can be retaken.
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// A first visit, just after signing in with "I'm here to test" (the sign-in itself: signin.spec.ts).
test.use({
  storageState: { cookies: [], origins: [{ origin: "http://localhost:3100", localStorage: [{ name: "spp-navigator-signed-in", value: "test" }] }] },
  viewport: { width: 1440, height: 900 },
});

test("the tour opens on the first visit, visits the pages and does not come back", async ({ page }) => {
  await page.goto("/");
  const tour = page.getByRole("dialog");
  await expect(tour).toContainText("Welcome to SPP Navigator");
  await expect(tour).toContainText("Step 1 of 13");

  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  const serious = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.help}`)).toEqual([]);

  const next = tour.getByRole("button", { name: "Next" });
  await next.click();
  await expect(tour.getByRole("heading", { name: "Four sections" })).toBeVisible();
  await page.keyboard.press("ArrowLeft"); // the keyboard moves too
  await expect(tour.getByRole("heading", { name: "Welcome to SPP Navigator" })).toBeVisible();
  for (let i = 0; i < 8; i++) await next.click();
  await expect(page).toHaveURL(/\/requests$/);
  await expect(tour.getByRole("heading", { name: "Authority requests" })).toBeVisible();
  await next.click();
  await next.click();
  await expect(page).toHaveURL(/\/chain-constructor$/);
  await next.click();
  await next.click();
  await expect(page).toHaveURL(/\/$/);
  await tour.getByRole("button", { name: "Finish" }).click();
  await expect(tour).toBeHidden();

  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: /Portfolio/ })).toBeVisible();
  await expect(page.getByRole("dialog")).toBeHidden();
});

test("skipping closes the tour, and the sidebar button starts it again", async ({ page }) => {
  await page.goto("/what-if");
  await page.getByRole("dialog").getByRole("button", { name: "Skip tour" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await page.getByRole("button", { name: "Take the tour" }).click();
  await expect(page.getByRole("dialog")).toContainText("Step 1 of 13");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
});
