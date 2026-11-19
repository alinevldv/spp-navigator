"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const LINKS = [
  ["/", "Portfolio"],
  ["/requests", "Authority requests"],
  ["/supply-map", "Supply chain map"],
  ["/dependencies", "Single points of failure"],
  ["/early-warning", "Early warnings"],
  ["/country", "Country view"],
  ["/plan", "Fill in the plan"],
  ["/export", "Export SPP"],
  ["/plans", "Plans and reviews"],
  ["/what-if", "What-if and review"],
  ["/procedures", "Procedure library"],
  ["/union-list", "Union list versions"],
  ["/data-quality", "Data quality"],
  ["/edit", "Edit data and sign off"],
] as const;

export function Sidebar() {
  const path = usePathname();
  const s = useSettings();
  const datasets = useApi(async () => unwrap(await api.GET("/datasets")), []);
  return (
    <aside className="side">
      <div className="brand">SPP Navigator</div>
      <div className="small muted">EU Shortage Prevention Plans, scored with EMA&apos;s rules (EMA/160238/2026).</div>
      <nav aria-label="Pages">
        {LINKS.map(([href, label]) => (
          <Link key={href} href={href} className={path === href || (href !== "/" && path.startsWith(href)) ? "active" : ""}>
            {label}
          </Link>
        ))}
      </nav>
      <label htmlFor="dataset">Dataset</label>
      <select id="dataset" value={s.datasetId} onChange={(e) => s.set({ datasetId: Number(e.target.value) })}>
        {(datasets.data ?? [{ id: s.datasetId, name: "…" }]).map((d) => (
          <option key={d.id} value={d.id}>{d.name}</option>
        ))}
      </select>
      <label htmlFor="asof">Assessment date</label>
      <input id="asof" type="date" value={s.asOf} onChange={(e) => e.target.value && s.set({ asOf: e.target.value })} />
      <div className="small muted">Alpenrose&apos;s answer key assumes 2026-11-19.</div>
      <label htmlFor="user">Your name (for edits and sign-offs)</label>
      <input id="user" value={s.user} onChange={(e) => s.set({ user: e.target.value })} placeholder="e.g. M. Keller" />
    </aside>
  );
}
