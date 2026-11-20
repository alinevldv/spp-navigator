// The four sections of the app and their sub-tabs (PLAN.md step 25). Each sub-tab keeps its own
// address, so links and bookmarks work; the sidebar shows the sections, the bar on top the sub-tabs.
export type SubTab = { href: string; label: string };
export type Section = { id: string; label: string; tabs: SubTab[] };

export const SECTIONS: Section[] = [
  {
    id: "overview",
    label: "Overview",
    tabs: [
      { href: "/", label: "Dashboard" },
      { href: "/tasks", label: "My tasks" },
      { href: "/alerts", label: "Alerts" },
      { href: "/country", label: "Country view" },
      { href: "/early-warning", label: "Early warnings" },
      { href: "/trends", label: "Trends" },
      { href: "/oversight", label: "Oversight" },
      { href: "/compare", label: "Compare" },
    ],
  },
  {
    id: "plans",
    label: "Plans",
    tabs: [
      { href: "/requests", label: "Authority requests" },
      { href: "/crisis", label: "Crisis board" },
      { href: "/notifications", label: "Notifications" },
      { href: "/checklist", label: "Checklist" },
      { href: "/plan", label: "Fill in the plan" },
      { href: "/export", label: "Export" },
      { href: "/plans", label: "Plans and reviews" },
    ],
  },
  {
    id: "supply",
    label: "Supply chain",
    tabs: [
      // Not "/constructor": that folder name collides with a built-in JavaScript property in Next's dev tools.
      { href: "/chain-constructor", label: "Constructor" },
      { href: "/supply-map", label: "Supply chain map" },
      { href: "/dependencies", label: "Single points of failure" },
      { href: "/sub-tier", label: "Sub-tier" },
      { href: "/stress-test", label: "Stress test" },
      { href: "/risk-events", label: "Risk events" },
      { href: "/what-if", label: "What-if" },
      { href: "/suppliers", label: "Suppliers" },
    ],
  },
  {
    id: "data",
    label: "Data and governance",
    tabs: [
      { href: "/datasets", label: "Datasets" },
      { href: "/company-data", label: "Company data" },
      { href: "/import-inbox", label: "Import inbox" },
      { href: "/data-quality", label: "Data quality" },
      { href: "/edit", label: "Edit and sign-off" },
      { href: "/review-triggers", label: "Review triggers" },
      { href: "/procedures", label: "Procedures" },
      { href: "/union-list", label: "Union list" },
      { href: "/people", label: "People and roles" },
      { href: "/compendium", label: "Compendium" },
    ],
  },
];

/** The section a page belongs to; product pages belong to Overview. */
export function sectionFor(pathname: string): Section {
  return (
    SECTIONS.find((s) => s.tabs.some((t) => (t.href === "/" ? pathname === "/" : pathname.startsWith(t.href)))) ??
    SECTIONS[0]
  );
}

export function isActive(tab: SubTab, pathname: string): boolean {
  if (tab.href === "/") return pathname === "/" || pathname.startsWith("/groups/");
  return pathname === tab.href || pathname.startsWith(`${tab.href}/`) || pathname.startsWith(`${tab.href}?`);
}
