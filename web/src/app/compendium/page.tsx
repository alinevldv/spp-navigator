"use client";
// Compendium: every term the "i" icons explain, in full, with the rule it comes from and EMA's
// reference. Each "Learn more" opens this page at its term (/compendium#term).
import { useEffect, useRef, useState } from "react";
import { Loading } from "@/components/ui";
import { useExplanations } from "@/lib/explanations";

export default function CompendiumPage() {
  const all = useExplanations();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState("");
  const list = useRef<HTMLDivElement>(null);
  const entries = Object.entries(all).sort((a, b) => a[1].title.localeCompare(b[1].title));
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = entries.filter(([, e]) => words.every((w) => `${e.title} ${e.short} ${e.text}`.toLowerCase().includes(w)));

  // Open at the term in the address (#term), once the texts have loaded.
  useEffect(() => {
    const go = () => {
      const key = decodeURIComponent(window.location.hash.slice(1));
      if (!key) return;
      setActive(key);
      document.getElementById(`term-${key}`)?.scrollIntoView({ block: "start" });
    };
    go();
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, [entries.length]);

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Compendium</h1>
        <span className="small muted">Every term explained in full, with the rule and EMA document it comes from.</span>
        <input aria-label="Search the compendium" placeholder="Search terms…" value={query} onChange={(e) => setQuery(e.target.value)} style={{ marginLeft: "auto", width: 240 }} />
      </div>
      <Loading error={null} loading={entries.length === 0} />
      <div className="cols" style={{ gridTemplateColumns: "minmax(200px, 1fr) minmax(0, 3fr)" }}>
        <nav className="box panel" aria-label="Terms">
          <div className="fill" tabIndex={0} role="region" aria-label="Term list">
            {shown.map(([k, e]) => (
              <a key={k} href={`#${k}`} className={`listbtn ${active === k ? "on" : ""}`} aria-current={active === k ? "true" : undefined}>
                <span>{e.title}</span>
              </a>
            ))}
          </div>
        </nav>
        <div className="box panel">
          <div className="fill compendium" tabIndex={0} role="region" aria-label="Explanations" ref={list}>
            {shown.length === 0 && entries.length > 0 && <p className="muted">No term matches “{query}”.</p>}
            {shown.map(([k, e]) => (
              <article key={k} id={`term-${k}`} className={active === k ? "term on" : "term"} aria-labelledby={`title-${k}`}>
                <h2 id={`title-${k}`}>{e.title}</h2>
                <p className="term-short">{e.short}</p>
                <p>{e.text}</p>
                <p className="small muted">Based on: {e.based_on}</p>
              </article>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
