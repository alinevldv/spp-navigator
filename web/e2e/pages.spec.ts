// Every page loads without errors and passes an accessibility check; the main flows work.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const PAGES: [string, string][] = [
  ["/", "Portfolio"],
  ["/requests", "Authority requests"],
  ["/groups/G01", "Product"],
  ["/supply-map", "Supply chain map"],
  ["/dependencies", "Single points of failure"],
  ["/early-warning", "Early warnings"],
  ["/country?c=MT", "Country view"],
  ["/plan?group=G04", "Fill in the plan"],
  ["/export?group=G04", "Export SPP"],
  ["/plans", "Plans and reviews"],
  ["/what-if", "What-if"],
  ["/review-triggers", "Review triggers"],
  ["/geo-signals", "Geo signals"],
  ["/procedures", "Procedure library"],
  ["/union-list", "Union list versions"],
  ["/data-quality", "Data quality"],
  ["/edit", "Edit data and sign off"],
];

function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  return errors;
}

for (const [path, heading] of PAGES) {
  test(`${path} loads, has no errors and passes the accessibility check`, async ({ page }) => {
    const errors = watchErrors(page);
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(errors).toEqual([]);
    const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    const serious = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.help} at ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  });
}

test("portfolio row opens the product, and an i explains a class", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("row", { name: /G04/ }).click();
  await expect(page).toHaveURL(/\/groups\/G04/);
  await page.getByRole("button", { name: "About Final risk classification" }).first().click();
  await expect(page.getByRole("tooltip")).toContainText("R-FC-1");
});

test("export of G04 is blocked with the reason, G01 is ready", async ({ page }) => {
  await page.goto("/export?group=G04");
  await expect(page.getByText("Export blocked.")).toBeVisible();
  await expect(page.getByText(/M-02: in place but no description/)).toBeVisible();
  await page.goto("/export?group=G01");
  await expect(page.getByText(/Complete: ready to export/)).toBeVisible();
});

test("what-if: stopping S05 for 6 months affects four products", async ({ page }) => {
  await page.goto("/what-if");
  await expect(page.locator(".tile").filter({ hasText: "Groups losing supply" })).toContainText("4");
});

test("plan form shows G04 at 95% with M-02 missing", async ({ page }) => {
  await page.goto("/plan?group=G04");
  await expect(page.getByText(/Whole plan: 95%/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Cannot provide it? Justify instead" })).toBeVisible();
});

for (const path of ["/", "/groups/G01", "/early-warning", "/plan?group=G04", "/what-if"]) {
  test(`${path} passes the accessibility check in dark mode`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    const serious = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.help} at ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  });
}

test("geo signals: the fictional Zibo earthquake comes first and G01 runs short", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/geo-signals");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  await page.getByRole("button", { name: "Load fictional sample" }).click();
  const first = page.getByRole("region", { name: "Signals" }).getByRole("button").first();
  await expect(first).toContainText("Earthquake in China (fictional sample)");
  await expect(first).toContainText("shortage expected: G01");
  await expect(page.getByRole("heading", { level: 2, name: "Earthquake in China (fictional sample)" })).toBeVisible();
  const overflow = await page.evaluate(() => {
    const main = document.querySelector("main")!;
    return main.scrollHeight - main.clientHeight;
  });
  expect(overflow).toBeLessThanOrEqual(1); // still one screen with data in it
});
