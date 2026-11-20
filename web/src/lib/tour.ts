// The training tour shown the first time the app is opened (PLAN.md step 29). Each step can open a
// page and point at one part of it (a CSS selector); without a target the step sits in the middle.
// The texts explain the app, not the rules: those stay in the "i" icons, fed by the API.

export type TourStep = {
  title: string;
  text: string;
  path?: string; // page to open before showing the step
  target?: string; // CSS selector of the element to highlight
};

export const TOUR_STEPS: TourStep[] = [
  {
    title: "Welcome to SPP Navigator",
    text:
      "This tool helps prepare a Shortage Prevention Plan (SPP) for every prescription medicine, as the new EU " +
      "pharmaceutical rules will require. It scores each product with EMA's rules, shows why, lists what data is " +
      "missing and exports the plan in EMA's template. This short tour shows where everything is. All data is fictional.",
  },
  {
    title: "Four sections",
    text:
      "Overview shows the whole portfolio. Plans is where plans are filled in, exported and answered to authorities. " +
      "Supply chain is for modelling sites and testing what happens if one stops. Data and governance holds the data, " +
      "its quality checks and the sign-offs.",
    path: "/",
    target: '[data-tour="sections"]',
  },
  {
    title: "Search",
    text: "Find any product, site (also by the names other systems use), country or page. Press Ctrl+K (Cmd+K on a Mac) anywhere.",
    path: "/",
    target: '[data-tour="search"]',
  },
  {
    title: "Sub-tabs",
    text: "Each section has sub-tabs along the top. Every sub-tab fits on one screen; long lists scroll inside their own box.",
    path: "/",
    target: '[data-tour="subtabs"]',
  },
  {
    title: "Your settings",
    text:
      "Choose the dataset (the company) and the assessment date: scores count notifications and market data back from " +
      "this date. Enter your name before editing or signing off: every change is recorded with who made it.",
    path: "/",
    target: '[data-tour="settings"]',
  },
  {
    title: "The portfolio",
    text:
      "One row per product group: patient impact, supply risk and the final class (HIGH, MEDIUM or LOW) that sets how " +
      "much the plan must contain. Click a row to open the product and see the reasons behind every score.",
    path: "/",
    target: '[data-tour="portfolio"]',
  },
  {
    title: "The \"i\" icons",
    text:
      "Every flag and class has an \"i\". Hover over it or click it for a plain explanation and the EMA rule it comes from.",
    path: "/",
    target: '[data-tour="tiles"] .info-i',
  },
  {
    title: "Risk matrix",
    text: "Patient impact against supply risk. Click a cell to show only the product groups in it.",
    path: "/",
    target: '[data-tour="risk-matrix"]',
  },
  {
    title: "Authority requests",
    text:
      "When an authority asks for a plan, the company has two days to send it. Log the request here to see the " +
      "deadline and a checklist of what is still needed.",
    path: "/requests",
    target: "main h1",
  },
  {
    title: "Fill in and export",
    text:
      "Fill in the plan section by section, then export it as Word or PDF in EMA's template. The export is blocked " +
      "while something the plan must contain is missing, and the reason is shown.",
    path: "/export",
    target: "main h1",
  },
  {
    title: "Supply chain constructor",
    text:
      "Model a product's supply chain: add or switch off sites, change volume shares and see the new scores at once. " +
      "Changes stay in a draft until you apply them.",
    path: "/chain-constructor",
    target: "main h1",
  },
  {
    title: "Company data",
    text:
      "Create a new, empty dataset and enter a company's data table by table, or add rows to the current one. " +
      "Edit and sign-off, the data quality checks and the change history are in this section too.",
    path: "/company-data",
    target: "main h1",
  },
  {
    title: "You are ready",
    text: "That's the tour. You can take it again at any time with \"Take the tour\" at the bottom of the sidebar.",
    path: "/",
  },
];

export const TOUR_DONE_KEY = "spp-navigator-tour-done";
