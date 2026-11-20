// Every page loads without errors and passes an accessibility check; the main flows work.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const PAGES: [string, string][] = [
  ["/", "Portfolio"],
  ["/requests", "Authority requests"],
  ["/groups/G01", "Product"],
  ["/chain-constructor", "Supply chain constructor"],
  ["/supply-map", "Supply chain map"],
  ["/dependencies", "Single points of failure"],
  ["/early-warning", "Early warnings"],
  ["/country?c=MT", "Country view"],
  ["/plan?group=G04", "Fill in the plan"],
  ["/export?group=G04", "Export SPP"],
  ["/plans", "Plans and reviews"],
  ["/what-if", "What-if"],
  ["/review-triggers", "Review triggers"],
  ["/procedures", "Procedure library"],
  ["/union-list", "Union list versions"],
  ["/data-quality", "Data quality"],
  ["/edit", "Edit data and sign off"],
  ["/company-data", "Company data"],
  ["/tasks", "My tasks"],
  ["/datasets", "Datasets"],
  ["/checklist?group=G04", "Checklist"],
  ["/compare", "Compare datasets"],
  ["/suppliers", "Supplier confirmations"],
  ["/compendium", "Compendium"],
  ["/sub-tier", "Suppliers' sources"],
  ["/stress-test", "Stress test"],
  ["/import-inbox", "Import inbox"],
  ["/risk-events", "Risk events"],
  ["/alerts", "Alerts"],
  ["/trends", "Trends"],
  ["/people", "People and roles"],
  ["/crisis", "Crisis board"],
  ["/notifications", "Notification assistant"],
  ["/oversight", "Oversight summary"],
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
  const tip = page.getByRole("tooltip");
  await expect(tip).toContainText("Patient impact combined with supply chain risk"); // the short text
  await expect(tip).not.toContainText("R-FC-1"); // no rule codes in the hover
  await tip.getByRole("link", { name: "Learn more →" }).click();
  await expect(page).toHaveURL(/\/compendium#final_class$/);
  const entry = page.getByRole("article", { name: "Final risk classification" });
  await expect(entry).toContainText("Based on: Final risk classification (rule R-FC-1), EMA's guidance on Shortage Prevention Plans");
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

for (const path of ["/", "/groups/G01", "/early-warning", "/plan?group=G04", "/what-if", "/chain-constructor", "/company-data", "/trends"]) {
  test(`${path} passes the accessibility check in dark mode`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    const serious = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.help} at ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  });
}


test("constructor: remove S11 from G02, see SC-C1, spread the volume and apply", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/chain-constructor");
  await expect(page.getByRole("combobox", { name: "Product group" })).toHaveValue("G02");
  await page.getByRole("button", { name: "Remove S11 from ActSub" }).click();
  const result = page.getByRole("region", { name: "Draft: Result" });
  await expect(result.getByRole("row", { name: /^Few sites/ })).toContainText("met"); // SC-C1
  await expect(result).toContainText("shares add up to 60%");
  await page.getByRole("button", { name: "Spread proportionally" }).first().click();
  await expect(result).not.toContainText("shares add up to 60%");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Apply to data" }).click();
  await expect(page.getByText(/Applied: \d+ change\(s\)/)).toBeVisible();
  // After applying, the current data is the new chain: no difference left.
  await expect(page.getByRole("button", { name: "Apply to data" })).toBeDisabled();
  const overflow = await page.evaluate(() => {
    const main = document.querySelector("main")!;
    return main.scrollHeight - main.clientHeight;
  });
  expect(overflow).toBeLessThanOrEqual(1);
});

test("company data: create an empty dataset, add a group and a product, see it scored", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/company-data");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  await page.getByLabel("New dataset name").fill("E2E Testco");
  await page.getByRole("button", { name: "Create empty dataset" }).click();
  await expect(page.getByText(/Created "E2E Testco"/)).toBeVisible();
  await expect(page.getByLabel("Dataset", { exact: true })).toHaveValue(/\d+/);
  await expect(page.getByLabel("Dataset", { exact: true }).locator("option:checked")).toHaveText("E2E Testco");

  const tables = page.getByRole("navigation", { name: "Tables" });
  await tables.getByRole("button", { name: /Product groups/ }).click();
  const form = page.getByRole("form", { name: "Add a row to Product groups" });
  await expect(form.getByRole("button", { name: "Add row" })).toBeDisabled(); // the group ID is required
  await form.getByLabel("product_group_id *").fill("Q01");
  await form.getByLabel("inn").fill("Testolol");
  await form.getByLabel("pharmaceutical_form").fill("Tablet");
  await form.getByRole("button", { name: "Add row" }).click();
  await expect(page.getByText("Added Q01.")).toBeVisible();

  await tables.getByRole("button", { name: /^Products/ }).click();
  const products = page.getByRole("form", { name: "Add a row to Products" });
  await products.getByLabel("product_id *").fill("X1");
  await products.getByLabel("product_group_id").selectOption("Q01"); // picked from the groups just added
  await products.getByLabel("legal_status_by_country").fill("DE:Rx; FR:Rx");
  await products.getByRole("button", { name: "Add row" }).click();
  await expect(page.getByText("Added X1.")).toBeVisible();

  // Step 34: edit a row in place; the identifier cannot change.
  await page.getByRole("button", { name: "Edit X1" }).click();
  const edit = page.getByRole("form", { name: "Edit X1" });
  await expect(edit.getByLabel("product_id *")).toBeDisabled();
  await edit.getByLabel("trade_name").fill("Testolol 10 mg tablets");
  await edit.getByLabel("markets").fill("DE; FR");
  await edit.getByRole("button", { name: "Save 2 changes" }).click();
  await expect(page.getByText(/Saved X1: trade_name: '' → 'Testolol 10 mg tablets'; markets: '' → 'DE; FR'/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Products rows" })).toContainText("Testolol 10 mg tablets");

  // A wrong value is refused with the reason.
  await tables.getByRole("button", { name: /Pack sizes/ }).click();
  const packs = page.getByRole("form", { name: "Add a row to Pack sizes" });
  await packs.getByLabel("product_id *").selectOption("X1");
  await packs.getByLabel("country *").fill("DE");
  await packs.getByLabel("pack_size *").fill("lots");
  await packs.getByLabel("unit *").fill("tablets");
  await packs.getByRole("button", { name: "Add row" }).click();
  await expect(page.getByText(/'lots' is not a valid whole number/)).toBeVisible();

  await page.goto("/");
  await expect(page.getByRole("row", { name: /^Q01 .*Testolol Tablet/ })).toBeVisible(); // a near-threshold flag may sit after the ID
});

test("company data: paste rows from Excel, check them, add the good ones", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/company-data");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  await page.getByLabel("New dataset name").fill("E2E Bulkco");
  await page.getByRole("button", { name: "Create empty dataset" }).click();
  await expect(page.getByText(/Created "E2E Bulkco"/)).toBeVisible();
  await page.getByRole("navigation", { name: "Tables" }).getByRole("button", { name: /^Sites/ }).click();
  await page.getByRole("tab", { name: "Add many rows" }).click();
  await page.getByLabel(/Paste rows copied from Excel/).fill("site_id\tname\tcountry\nS1\tPlant one\tNL\nS2\tPlant two\tDE\n\tNo ID\tFR\n");
  await page.getByRole("button", { name: "Check" }).click();
  const result = page.getByRole("region", { name: "Check result" });
  await expect(result.getByRole("row", { name: /^2 S1 OK/ })).toBeVisible();
  await expect(result.getByRole("row", { name: /^4 .*Fill in site_id/ })).toBeVisible();
  await page.getByRole("button", { name: "Add 2 rows" }).click();
  await expect(page.getByText(/Added 2 row\(s\); 1 with problems were left out/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Sites rows" }).getByRole("row")).toHaveCount(3); // header + 2
});

test("my tasks: G01's low stock comes first, and the role filter narrows sign-offs", async ({ page }) => {
  await page.goto("/tasks");
  const tasks = page.getByRole("region", { name: "Tasks" });
  await expect(tasks.getByRole("row").nth(1)).toContainText("Stock below one month: Amoxicillin");
  await expect(tasks.getByRole("row", { name: /Sign off Market share/ }).first()).toBeVisible();
  await page.getByLabel("Role").selectOption("Supply Chain");
  await expect(tasks.getByRole("row", { name: /Sign off Supply chain map/ }).first()).toBeVisible();
  await expect(tasks.getByRole("row", { name: /Sign off Market share/ })).toHaveCount(0);
  await tasks.getByRole("link", { name: /Stock below one month/ }).click();
  await expect(page).toHaveURL(/\/early-warning/);
});

test("datasets: copy Alpenrose, rename the copy, import files, delete with confirmation", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/datasets");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  const table = page.getByRole("region", { name: "Datasets" });
  const alpenrose = table.getByRole("row", { name: /Alpenrose/ }).first();
  await expect(alpenrose.getByRole("link", { name: "Download CSV" })).toHaveAttribute("href", /\/datasets\/1\/csv$/);

  await alpenrose.getByRole("button", { name: "Copy" }).click();
  const action = page.getByRole("form", { name: "Dataset action" });
  await action.getByRole("textbox").fill("E2E scenario");
  await action.getByRole("button", { name: "Copy" }).click();
  await expect(page.getByText('Copied as "E2E scenario" and selected.')).toBeVisible();
  await expect(page.getByLabel("Dataset", { exact: true }).locator("option:checked")).toHaveText("E2E scenario");

  const copy = table.getByRole("row", { name: /E2E scenario/ });
  await copy.getByRole("button", { name: "Rename" }).click();
  await action.getByRole("textbox").fill("E2E scenario 2027");
  await action.getByRole("button", { name: "Rename" }).click();
  await expect(page.getByText('Renamed to "E2E scenario 2027".')).toBeVisible();

  await page.getByLabel("CSV files").setInputFiles([
    { name: "product_groups.csv", mimeType: "text/csv", buffer: Buffer.from("product_group_id,inn\nQ01,Testolol\n") },
    { name: "products.csv", mimeType: "text/csv", buffer: Buffer.from("product_id,product_group_id,legal_status_by_country\nX1,Q01,DE:Rx\n") },
  ]);
  await page.getByLabel("Imported dataset name").fill("E2E imported");
  await page.getByRole("button", { name: "Import 2 files" }).click();
  await expect(page.getByText(/Imported "E2E imported" from 2 file/)).toBeVisible();

  const scenario = table.getByRole("row", { name: /E2E scenario 2027/ });
  await scenario.getByRole("button", { name: "Delete" }).click();
  await action.getByRole("textbox").fill("wrong name");
  await action.getByRole("button", { name: "Delete for good" }).click();
  await expect(page.getByText("Type the dataset's name exactly to confirm")).toBeVisible();
  await action.getByRole("textbox").fill("E2E scenario 2027");
  await action.getByRole("button", { name: "Delete for good" }).click();
  await expect(page.getByText('Deleted "E2E scenario 2027".')).toBeVisible();
  await expect(table.getByRole("row", { name: /E2E scenario 2027/ })).toHaveCount(0);
});

test("search: Ctrl+K finds a site by its alias and opens the what-if for it", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Control+k");
  const box = page.getByRole("dialog", { name: "Search" });
  await box.getByRole("combobox").fill("LSB Bergamo");
  await expect(box.getByRole("option").first()).toContainText("S05");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/what-if\?site=S05/);
  await expect(page.getByRole("dialog", { name: "Search" })).toBeHidden();

  await page.getByRole("button", { name: /^Search/ }).click();
  await box.getByRole("combobox").fill("sign off");
  await expect(box.getByRole("option", { name: /Edit and sign-off/ })).toBeVisible();
  const result = await new AxeBuilder({ page }).include(".search-box").withTags(["wcag2a", "wcag2aa"]).analyze();
  expect(result.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "Search" })).toBeHidden();
});

test("undo: a row added by mistake is removed again from the change history", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/company-data");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  await page.getByLabel("New dataset name").fill("E2E Undo");
  await page.getByRole("button", { name: "Create empty dataset" }).click();
  await expect(page.getByText(/Created "E2E Undo"/)).toBeVisible();
  await page.getByRole("navigation", { name: "Tables" }).getByRole("button", { name: /^Sites/ }).click();
  const form = page.getByRole("form", { name: "Add a row to Sites" });
  await form.getByLabel("site_id *").fill("S1");
  await form.getByRole("button", { name: "Add row" }).click();
  await expect(page.getByText("Added S1.")).toBeVisible();

  await page.goto("/edit");
  await page.getByRole("tab", { name: "Change history" }).click();
  const history = page.getByRole("region", { name: "Change history" });
  await history.getByRole("row", { name: /add_row sites S1/ }).getByRole("button", { name: /Undo/ }).click();
  await expect(page.getByText("Undone: sites row S1 removed again. Scores are recalculated.")).toBeVisible();
  await expect(history.getByRole("row", { name: /add_row sites S1/ })).toContainText("undone");
});

test("checklist: G04's next step is its management measures, and the link opens the plan form", async ({ page }) => {
  await page.goto("/checklist?group=G04");
  const steps = page.getByRole("region", { name: "Checklist steps" });
  const next = steps.getByRole("row", { name: /next/ });
  await expect(next).toContainText("Complete Management measures");
  await expect(next).toContainText("missing: M-02");
  await next.getByRole("link").click();
  await expect(page).toHaveURL(/\/plan\?group=G04/);
});

test("export page offers the evidence pack for the chosen group", async ({ page }) => {
  await page.goto("/export?group=G01");
  const link = page.getByRole("link", { name: "Download evidence pack" });
  await expect(link).toHaveAttribute("href", /\/datasets\/1\/groups\/G01\/evidence-pack\?as_of=2026-11-19/);
  const response = await page.request.get((await link.getAttribute("href"))!);
  expect(response.headers()["content-type"]).toBe("application/zip");
});

test("compare: a scenario copy without S11 for G01 shows G01's differences", async ({ page, request }) => {
  // Two fresh copies, so changes other tests made to the shared demo data do not matter.
  const api = "http://localhost:8100";
  const copy = async (name: string) => (await (await request.post(`${api}/datasets/1/copy`, { data: { name, user: "E2E" } })).json()).id;
  await copy("E2E compare A");
  const b = await copy("E2E compare B");
  const removed = await request.delete(`${api}/datasets/${b}/tables/supply_links/rows`, {
    params: { row_key: "G01 | ActSub | Amoxicillin trihydrate | S11", user: "E2E" },
  });
  expect(removed.ok()).toBeTruthy();
  await page.goto("/compare");
  await page.getByLabel("Dataset A").selectOption({ label: "E2E compare A" });
  await page.getByLabel("Dataset B").selectOption({ label: "E2E compare B" });
  const groups = page.getByRole("region", { name: "Compared groups" });
  await expect(groups.getByRole("row")).toHaveCount(2); // header + G01
  await groups.getByRole("button", { name: "G01" }).click();
  await expect(page.getByRole("region", { name: "Differences" })).toContainText("ActSub | Amoxicillin trihydrate | S11");
});

test("suppliers: a supplier reports an interruption, the company accepts it as a potential shortage", async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  const sent = await (await request.post("http://localhost:8100/datasets/1/suppliers/S16/send", { data: { user: "E2E" } })).json();

  // The supplier's side: personal link, no sign-in.
  await page.goto(new URL(sent.link).pathname);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Alpenrose Pharma Europe B.V.");
  const accessibility = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  expect(accessibility.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
  await page.getByLabel("From", { exact: true }).fill("2027-03-01");
  await page.getByLabel("Until (if known)").fill("2027-04-15");
  await page.getByLabel("Reason").selectOption("ManufCapacity");
  await page.getByRole("button", { name: "Send my answers" }).click();
  await expect(page.getByRole("heading", { name: "Thank you" })).toBeVisible();
  await page.goto(new URL(sent.link).pathname);
  await expect(page.getByRole("heading", { name: "Already answered" })).toBeVisible();

  // The company's side: review and accept.
  await page.goto("/suppliers");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E reviewer");
  await page.getByRole("tab", { name: "Answers to review" }).click();
  const answers = page.getByRole("region", { name: "Answers to review" });
  await expect(answers).toContainText("Planned interruption at S16 from 2027-03-01 to 2027-04-15");
  await answers.getByRole("button", { name: "Accept all from S16" }).click();
  await expect(page.getByText(/change\(s\) accepted: the data is updated/)).toBeVisible();
  await page.getByRole("tab", { name: "Outbox" }).click();
  await expect(page.getByRole("region", { name: "Outbox" })).toContainText("please confirm your supply data for Rhône Synthèse SAS");
});

test("dashboard: scope and class filters, country share, near flag, matrix, tasks and suppliers", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const table = page.getByRole("region", { name: "Product groups" });
  await expect(page.getByRole("button", { name: /In scope 19/ })).toHaveAttribute("aria-pressed", "true");
  await expect(table.getByRole("row", { name: /^G01 Amoxicillin Hard capsule HIGH patient impact HIGH, supply risk HIGH/ })).toBeVisible();

  await page.getByRole("button", { name: /^HIGH 8/ }).click(); // hide HIGH
  await expect(table.getByRole("row", { name: /^G01 / })).toHaveCount(0);
  await page.getByRole("button", { name: /^HIGH 8/ }).click();

  await page.getByLabel("Marketed in").selectOption("PT");
  await expect(table.getByRole("columnheader", { name: /Share PT %/ })).toBeVisible();
  await expect(table.getByRole("row", { name: /^G01 / })).toContainText("55.0");
  await page.getByLabel("Marketed in").selectOption("");

  await table.getByRole("button", { name: /Near the threshold: one more counted notification \(5 -> 6\)/ }).hover();
  await expect(page.getByRole("tooltip")).toContainText("supply risk MEDIUM → HIGH");

  await page.getByRole("button", { name: /Patient impact LOW, supply risk LOW: 3 product group/ }).click();
  await expect(table.getByRole("row")).toHaveCount(4); // header + G03, G20, G21
  await page.getByRole("button", { name: "Show all" }).click();

  await page.getByRole("button", { name: /Out of scope 2/ }).click();
  await expect(table.getByRole("columnheader", { name: /Why no SPP is needed/ })).toBeVisible();
  await expect(table.getByRole("row")).toHaveCount(3);

  await expect(page.getByRole("list", { name: "Most urgent tasks" })).toContainText("Stock below one month: Amoxicillin");
  const suppliers = page.getByRole("list", { name: "Suppliers" });
  await page.getByLabel("Sort suppliers").selectOption("review");
  await expect(suppliers.getByRole("listitem").first()).toBeVisible();
});

test("no rule codes or EMA document numbers on the main pages", async ({ page }) => {
  for (const path of ["/", "/groups/G01", "/groups/G11", "/export?group=G04", "/checklist?group=G04", "/chain-constructor", "/requests"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    const text = await page.locator("main").innerText();
    expect(text.match(/R-(G|PI|SC|FC|MM|REF)-\d+|SC-C\d|EMA\/\d+\/\d+|§/g), path).toBeNull();
  }
});

test("sub-tier: G02's three API sites hide one 6-APA source; a supplier adds a source through its link", async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/sub-tier");
  const findings = page.getByRole("region", { name: "Sub-tier findings" });
  await expect(findings.getByRole("row").nth(1)).toContainText("G02");
  await expect(findings.getByRole("row").nth(1)).toContainText("hidden single source");
  await expect(findings.getByRole("row").nth(1)).toContainText(/([0-9]) of \1/); // every site (3, or 2 after the constructor test removed S11)

  const sent = await (await request.post("http://localhost:8100/datasets/1/suppliers/S22/send", { data: { user: "E2E" } })).json();
  await page.goto(new URL(sent.link).pathname);
  await page.getByRole("button", { name: "+ Add a source" }).click();
  await page.getByLabel("Input", { exact: true }).fill("Levothyroxine precursor T4-acid");
  await page.getByLabel("Company", { exact: true }).fill("Tisza Iodine Kft.");
  await page.getByLabel("Country (2 letters)").last().fill("HU");
  await page.getByRole("button", { name: "Send my answers" }).click();
  await expect(page.getByRole("heading", { name: "Thank you" })).toBeVisible();

  await page.goto("/suppliers");
  await page.getByRole("tab", { name: "Answers to review" }).click();
  await expect(page.getByRole("region", { name: "Answers to review" })).toContainText("New source: Levothyroxine precursor T4-acid");
});

test("constructor: a new active substance site in a draft supplies only after about 12 months", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/chain-constructor");
  await page.getByRole("combobox", { name: "Product group" }).selectOption("G01");
  await page.getByRole("button", { name: "+ site" }).first().click();
  const result = page.getByRole("region", { name: "Draft: Result" });
  await expect(result).toContainText("When the changes can supply");
  await expect(result).toContainText(/new site, about 12 months/);
});

test("stock outlook and stress test: G01 runs out in December; S16 is the most damaging site", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/groups/G01");
  await page.getByRole("tab", { name: "Stock outlook" }).click();
  await expect(page.getByText(/stock runs out in 2026-12/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Stock outlook" }).getByRole("row")).toHaveCount(13); // header + 12 months

  await page.goto("/stress-test");
  const sites = page.getByRole("region", { name: "Sites by impact" });
  await expect(sites.getByRole("row").nth(1)).toContainText("S16");
  await expect(sites.getByRole("row").nth(1)).toContainText("4 HIGH");
  await sites.getByRole("button", { name: "S11" }).click();
  const products = page.getByRole("region", { name: "Products if the site stopped" });
  await expect(products.getByRole("row", { name: /G01/ })).toContainText("a new site for ActSub");
});

test("import inbox: an ERP stock report is previewed, then applied", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/import-inbox");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByRole("list", { name: "Import profiles" })).toContainText("ERP stock report");
  await page.getByLabel("Export file").setInputFiles("../data/alpenrose/samples/erp_stock_report_2026-12-01.csv");
  await expect(page.getByText(/Received erp_stock_report_2026-12-01.csv/)).toBeVisible();
  const preview = page.getByRole("region", { name: "Import preview" });
  await expect(preview).toContainText("RIM-P21-OLD");
  await expect(preview.getByRole("row", { name: /G01 \| S30/ })).toContainText("on_hand_units");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page.getByText(/Applied erp_stock_report_2026-12-01.csv: 0 added, 5 changed, 0 removed, 3 left out/)).toBeVisible();
});

test("risk events: the import alert on S13 comes first and shows G04 short", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/risk-events");
  const events = page.getByRole("region", { name: "Events" });
  await expect(events.getByRole("row").nth(1)).toContainText("RE02");
  await expect(events.getByRole("row").nth(1)).toContainText("shortage expected");
  await expect(page.getByRole("region", { name: "Products hit" }).getByRole("row", { name: /G04/ })).toContainText("event ends");
  await events.getByRole("button", { name: "RE01" }).click();
  await expect(page.getByText(/Sites matched by city: S12/)).toBeVisible();
});

test("supplier documents: S13's missing quality agreement, sent by the supplier, accepted, then on file", async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/suppliers");
  await page.getByRole("tab", { name: "Documents" }).click();
  const required = page.getByRole("region", { name: "Required documents" });
  await expect(required.getByRole("row", { name: /S13/ })).toContainText("missing quality agreement");

  const sent = await (await request.post("http://localhost:8100/datasets/1/suppliers/S13/send", { data: { user: "E2E" } })).json();
  await page.goto(new URL(sent.link).pathname);
  await page.getByRole("button", { name: "+ Send a document" }).click();
  await page.getByLabel("Document kind").selectOption("quality agreement");
  await page.getByLabel("Document reference").fill("QA-S13-2026");
  await page.getByLabel("Document file").setInputFiles({ name: "qa.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 fictional") });
  await page.getByRole("button", { name: "Send my answers" }).click();
  await expect(page.getByRole("heading", { name: "Thank you" })).toBeVisible();

  await page.goto("/suppliers");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E QA");
  await page.getByRole("tab", { name: "Answers to review" }).click();
  await page.getByRole("button", { name: /Accept: New document: quality agreement QA-S13-2026/ }).click();
  await page.getByRole("tab", { name: "Documents" }).click();
  await expect(required.getByRole("row", { name: /S13/ })).toContainText("valid quality agreement · QA-S13-2026");
  await expect(required.getByRole("row", { name: /S13/ }).getByRole("link", { name: "file" })).toBeVisible();
});

test("alerts: a watchlist previews its digest, sends it, then has nothing new", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/alerts");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E lead");
  await page.getByLabel("Watchlist e-mail").fill("lead@alpenrose.example");
  await page.getByLabel("Watchlist role").selectOption("Supply Chain");
  await page.getByRole("button", { name: "Save watchlist" }).click();
  await expect(page.getByText("Watchlist for E2E lead saved.")).toBeVisible();
  await expect(page.getByRole("list", { name: "Next digest" })).toContainText("Stock below one month: Amoxicillin");
  await page.getByRole("button", { name: "Send now" }).click();
  await expect(page.getByText("Digest sent: it is in the Outbox.")).toBeVisible();
  await expect(page.getByRole("list", { name: "Next digest" })).toContainText("Nothing new since the last digest.");
});

test("trends: G01 has the lowest fill rate and G12's class change is listed", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/trends");
  await expect(page.getByRole("region", { name: "Delivery by product" }).getByRole("row").nth(1)).toContainText("G01");
  await expect(page.getByText(/G12 Vancomycin: MEDIUM → HIGH in 2025-12/)).toBeVisible();
  await page.getByRole("figure", { name: "Fill rate by month" }).getByLabel(/^2026-10:/).hover();
  await expect(page.getByRole("figure", { name: "Fill rate by month" })).toContainText("2026-10:");
});

test("crisis board: G15's update is due within a day, recording it moves the next one a week on", async ({ page }) => {
  await page.goto("/crisis");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  const ca01 = page.getByRole("region", { name: "Crisis action CA01" });
  const d1 = ca01.getByRole("row", { name: /Availability and supply data in ESMP/ });
  await expect(d1).toContainText("20 Nov 2026, 10:00 Brussels time");
  await expect(d1).toContainText("due soon");
  await expect(d1).toContainText("22 h left");
  await d1.getByLabel("What was sent for Availability and supply data in ESMP").fill("Weekly ESMP update for G15");
  await d1.getByRole("button", { name: "Record as sent" }).click();
  await expect(page.getByRole("status")).toContainText("sent by E2E tester");
  await expect(d1).toContainText("27 Nov 2026, 10:00 Brussels time");
  await expect(page.getByRole("region", { name: "Products in scope" })).toContainText("minimum stock level");
  await page.goto("/");
  await expect(page.getByRole("row", { name: /G15/ }).getByText("crisis", { exact: true })).toBeVisible();
});

test("notifications: draft SH19 for BfArM, mark the end date not yet known, record it as sent", async ({ page }) => {
  await page.goto("/notifications");
  await page.getByLabel("Your name (for edits and sign-offs)").fill("E2E tester");
  const actions = page.getByRole("table", { name: "Market actions table" });
  await expect(actions.getByRole("row", { name: /MA02/ })).toContainText("overdue");
  await expect(actions.getByRole("row", { name: /MA01/ })).toContainText("2026-11-30");
  const sh19 = page.getByRole("group", { name: "Shortage SH19" }); // other tests may leave open shortages too
  await sh19.getByRole("button", { name: "Draft for BfArM (DE)" }).click();
  const draft = page.getByRole("region", { name: "Draft" });
  await expect(draft).toContainText("Still missing: Expected end date");
  await expect(draft.getByRole("button", { name: "Record as sent" })).toBeDisabled();
  await draft.getByRole("row", { name: /Expected end date/ }).getByRole("checkbox").check();
  await expect(draft).toContainText("Ready");
  await draft.getByLabel("Authority's reference").fill("BfArM-TEST-1");
  await draft.getByRole("button", { name: "Record as sent" }).click();
  await expect(page.getByRole("status")).toContainText("BfArM notified of SH19");
  await expect(sh19.getByRole("button", { name: "Draft for BfArM (DE)" })).toHaveCount(0); // no longer missing
});
