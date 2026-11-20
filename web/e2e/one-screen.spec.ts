// Step 25: on a desktop screen every sub-tab fits without page scrolling; long lists scroll in
// their own small boxes instead.
import { expect, test } from "@playwright/test";

const SUBTABS = [
  "/", "/tasks", "/alerts", "/country?c=FR", "/early-warning", "/trends", "/compare",
  "/requests", "/checklist?group=G04", "/plan?group=G04", "/export?group=G04", "/plans",
  "/chain-constructor", "/supply-map", "/dependencies", "/sub-tier", "/stress-test", "/risk-events", "/what-if", "/suppliers",
  "/datasets", "/company-data", "/import-inbox", "/data-quality", "/edit", "/review-triggers", "/procedures", "/union-list", "/compendium",
  "/groups/G01", "/groups/G04", "/groups/G11",
];

test.use({ viewport: { width: 1440, height: 900 } });

for (const path of SUBTABS) {
  test(`${path} fits one screen at 1440 x 900`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(() => {
      const main = document.querySelector("main")!;
      return { main: main.scrollHeight - main.clientHeight, doc: document.documentElement.scrollHeight - window.innerHeight };
    });
    expect(overflow.main, "content below the screen inside the page area").toBeLessThanOrEqual(1);
    expect(overflow.doc, "the browser window scrolls").toBeLessThanOrEqual(1);
  });
}

test("the sidebar has four sections and the sub-tab bar follows the page", async ({ page }) => {
  await page.goto("/what-if");
  const sections = page.getByRole("navigation", { name: "Sections" }).getByRole("link");
  await expect(sections).toHaveText(["Overview", "Plans", "Supply chain", "Data and governance"]);
  await expect(page.getByRole("navigation", { name: "Supply chain sub-tabs" }).getByRole("link", { name: "What-if" }))
    .toHaveAttribute("aria-current", "page");
  await page.goto("/groups/G04");
  await expect(page.getByRole("navigation", { name: "Overview sub-tabs" })).toBeVisible();
});
