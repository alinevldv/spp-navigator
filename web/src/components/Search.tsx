"use client";
// Search everywhere (PLAN.md step 33): Ctrl+K (Cmd+K on a Mac) or the sidebar button opens a box
// that finds pages, product groups, products, sites, countries, procedures and shortage events.
import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, unwrap, type Schemas } from "@/lib/api";
import { SECTIONS } from "@/lib/sections";
import { useSettings } from "@/lib/settings";

type Hit = Schemas["SearchHit"];
const SearchContext = createContext<{ open: () => void }>({ open: () => {} });

export function useSearch() {
  return useContext(SearchContext);
}

/** Pages whose name matches every word, so "what if" or "sign" jump straight to a sub-tab. */
function pageHits(query: string): Hit[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return SECTIONS.flatMap((s) =>
    s.tabs
      .filter((t) => words.every((w) => `${s.label} ${t.label}`.toLowerCase().includes(w)))
      .map((t) => ({ kind: "page", id: t.href, label: t.label, detail: s.label, link: t.href })),
  );
}

export function SearchProvider({ children }: { children: ReactNode }) {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setShown(true);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
  return (
    <SearchContext.Provider value={{ open: () => setShown(true) }}>
      {children}
      {shown && <SearchBox onClose={() => setShown(false)} />}
    </SearchContext.Provider>
  );
}

function SearchBox({ onClose }: { onClose: () => void }) {
  const { datasetId } = useSettings();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => input.current?.focus(), []);
  useEffect(() => {
    let alive = true;
    const timer = window.setTimeout(async () => {
      const found = query.trim()
        ? unwrap(await api.GET("/datasets/{dataset_id}/search", { params: { path: { dataset_id: datasetId }, query: { q: query } } }))
        : [];
      if (alive) {
        setHits([...pageHits(query), ...found]);
        setActive(0);
      }
    }, 150);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [query, datasetId]);

  function go(hit: Hit | undefined) {
    if (!hit) return;
    onClose();
    router.push(hit.link);
  }

  function onKey(e: React.KeyboardEvent) {
    if (e.key === "Escape") onClose();
    if (e.key === "ArrowDown") (e.preventDefault(), setActive((a) => Math.min(a + 1, hits.length - 1)));
    if (e.key === "ArrowUp") (e.preventDefault(), setActive((a) => Math.max(a - 1, 0)));
    if (e.key === "Enter") go(hits[active]);
  }

  return (
    <div className="search-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="search-box" role="dialog" aria-modal="true" aria-label="Search">
        <input
          ref={input}
          role="combobox"
          aria-expanded={hits.length > 0}
          aria-controls="search-results"
          aria-activedescendant={hits.length ? `search-hit-${active}` : undefined}
          aria-label="Search products, sites, countries, pages"
          placeholder="Search products, sites, countries, pages…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={onKey}
        />
        <ul id="search-results" role="listbox" aria-label="Results">
          {hits.map((h, i) => (
            <li
              key={`${h.kind}-${h.id}`}
              id={`search-hit-${i}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? "on" : ""}
              onMouseEnter={() => setActive(i)}
              onClick={() => go(h)}
            >
              <span className="search-kind">{h.kind}</span>
              <span className="search-label">{h.label}</span>
              <span className="small muted">{h.detail}</span>
            </li>
          ))}
          {query.trim() && hits.length === 0 && <li className="muted small" role="presentation">Nothing found.</li>}
        </ul>
        <div className="small muted">↑ ↓ to move · Enter to open · Esc to close</div>
      </div>
    </div>
  );
}
