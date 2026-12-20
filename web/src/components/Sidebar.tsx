"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, unwrap } from "@/lib/api";
import { IN_BROWSER, startOver } from "@/lib/engine";
import { SECTIONS, sectionFor } from "@/lib/sections";
import { useSettings } from "@/lib/settings";
import { useSession } from "./AppShell";
import { useSearch } from "./Search";
import { useTour } from "./Tour";
import { useApi } from "@/lib/useApi";



export function Sidebar() {
  const path = usePathname();
  const s = useSettings();
  const tour = useTour();
  const search = useSearch();
  const session = useSession();
  const [mac, setMac] = useState(false);
  useEffect(() => setMac(/Mac|iPhone|iPad/.test(navigator.userAgent)), []);
  // Fetched again when the selected dataset changes, so a newly created dataset appears in the list.
  const datasets = useApi(async () => unwrap(await api.GET("/datasets")), [s.datasetId]);
  // The selected dataset was deleted (or this browser remembers one from another database): pick the first.
  const list = datasets.data;
  useEffect(() => {
    if (list && list.length > 0 && !list.some((d) => d.id === s.datasetId)) s.set({ datasetId: list[0].id });
  }, [list]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <aside className="side">
      <div className="brand">SPP Navigator</div>
      <div className="small muted">EU Shortage Prevention Plans, scored with EMA&apos;s rules.</div>
      <button className="secondary search-button" onClick={search.open} data-tour="search">
        <span>Search</span><kbd className="small">{mac ? "⌘ K" : "Ctrl K"}</kbd>
      </button>
      <nav aria-label="Sections" data-tour="sections">
        {SECTIONS.map((sec) => (
          <Link key={sec.id} href={sec.tabs[0].href} className={sectionFor(path).id === sec.id ? "active" : ""}>
            {sec.label}
          </Link>
        ))}
      </nav>
      <div data-tour="settings">
      <label htmlFor="dataset">Dataset</label>
      <select id="dataset" value={s.datasetId} onChange={(e) => s.set({ datasetId: Number(e.target.value) })}>
        {(datasets.data ?? [{ id: s.datasetId, name: "…" }]).map((d) => (
          <option key={d.id} value={d.id}>{d.name}</option>
        ))}
      </select>
      <label htmlFor="asof">Assessment date</label>
      <input id="asof" type="date" value={s.asOf} onChange={(e) => e.target.value && s.set({ asOf: e.target.value })} />
      <div className="small muted">Alpenrose&apos;s answer key assumes 2026-11-19.</div>
      {session.mode === "test" && (
        <>
          <label htmlFor="user">Your name (for edits and sign-offs)</label>
          <input id="user" value={s.user} onChange={(e) => s.set({ user: e.target.value })} placeholder="e.g. M. Keller" />
        </>
      )}
      </div>
      <button className="secondary tour-button" onClick={tour.start}>Take the tour</button>
      <div className="small muted" style={{ marginTop: 10 }}>
        {session.mode === "test" ? "Signed in for testing" : <>Signed in as <b>{session.name}</b></>} ·{" "}
        <button className="linklike small" onClick={session.signOut}>Sign out</button>
        {session.mode !== "test" && (
          <div className="role-chips" aria-label="Your roles" style={{ marginTop: 4 }}>
            {session.roles.map((r) => <span key={r} className="role-chip">{r}</span>)}
          </div>
        )}
      </div>
      {IN_BROWSER && (
        <div className="small muted" style={{ marginTop: 10 }}>
          Your changes stay in this browser.{" "}
          <button
            className="linklike small"
            onClick={() => window.confirm("Delete all your changes and go back to the original demo data?") && startOver()}
          >
            Start over
          </button>
        </div>
      )}
    </aside>
  );
}
