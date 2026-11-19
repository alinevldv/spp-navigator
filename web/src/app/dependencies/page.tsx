"use client";
// Single points of failure (step 15): which sites the portfolio depends on most, as a ranked table and
// a network map linking sites to the products they serve. Click a site to highlight its links.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Badge, Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Site = Schemas["SiteDependencies"];

export default function DependenciesPage() {
  const { datasetId, asOf } = useSettings();
  const [selected, setSelected] = useState<string | null>(null);
  const d = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/dependencies", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  return (
    <>
      <h1>Single points of failure<Info k="single_point" /> <span className="small muted" style={{ fontWeight: 400 }}>which sites and suppliers the portfolio depends on most<Info k="dependency_rank" /></span></h1>
      <Loading error={d.error} loading={d.loading && !d.data} />
      {d.data && (
        <>
          <div className="cols">
          <div className="box"><Network sites={d.data} selected={selected} onSelect={setSelected} /></div>
          <div className="stack">
          <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Sites ranked">
            <table>
              <thead>
                <tr>
                  <th>Site</th><th>Location</th>
                  <th className="num">HIGH products with no alternative<Info k="single_point" /></th>
                  <th className="num">All products with no alternative</th>
                  <th className="num">Products served</th><th>What-if</th>
                </tr>
              </thead>
              <tbody>
                {d.data.map((s) => (
                  <tr key={s.site_id} className="click" onClick={() => setSelected(selected === s.site_id ? null : s.site_id)}
                    style={selected === s.site_id ? { outline: "2px solid var(--brand)" } : undefined}>
                    <td><b>{s.site_id}</b> {s.name}</td>
                    <td>{s.city}, {s.country}</td>
                    <td className="num">{s.high_single_point_groups.join(", ") || ""}</td>
                    <td className="num">{s.single_point_groups.join(", ") || ""}</td>
                    <td className="num">{s.groups.length}</td>
                    <td><Link href={`/what-if?site=${s.site_id}`} onClick={(e) => e.stopPropagation()}>Stop this site…</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {selected ? <SiteDetail site={d.data.find((s) => s.site_id === selected)!} /> : <p className="small muted" style={{ margin: 0 }}>Click a site (in the map or the table) to see what depends on it.</p>}
          </div>
          </div>
        </>
      )}
    </>
  );
}

function SiteDetail({ site }: { site: Site }) {
  return (
    <div className="panel box" style={{ flex: "1 1 0" }}>
      <h3 style={{ margin: 0 }}>{site.site_id} {site.name} · {site.city}, {site.country}</h3>
      <div className="table-wrap fill" tabIndex={0} role="region" aria-label="What depends on this site">
        <table>
          <thead><tr><th>Product</th><th>Final class</th><th>Step</th><th>Material</th><th className="num">Share</th><th>Alternatives</th></tr></thead>
          <tbody>
            {site.dependencies.map((x, i) => (
              <tr key={i}>
                <td><Link href={`/groups/${x.group_id}`}>{x.group_id}</Link></td>
                <td><Badge level={x.final_class || "OUT OF SCOPE"} /></td>
                <td>{x.step_code}</td><td>{x.material}</td>
                <td className="num">{x.volume_share_pct === null || x.volume_share_pct === undefined ? "" : `${x.volume_share_pct}%`}</td>
                <td>{x.single_point ? <b style={{ color: "var(--danger)" }}>none: single point of failure</b> : x.alternatives.join(", ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// Network map: sites on the left (most critical at the top), products on the right. A red line means
// the site is a single point of failure for that product.
function Network({ sites, selected, onSelect }: { sites: Site[]; selected: string | null; onSelect: (s: string | null) => void }) {
  const shown = sites.filter((s) => s.single_point_groups.length > 0).slice(0, 14);
  const groups = [...new Set(shown.flatMap((s) => s.groups))].sort();
  const rowH = 26, top = 20, width = 640, leftX = 200, rightX = 480;
  const height = Math.max(shown.length, groups.length) * rowH + top * 2;
  const sy = (i: number) => top + i * rowH * (Math.max(shown.length, groups.length) / Math.max(shown.length, 1));
  const gy = (i: number) => top + i * rowH * (Math.max(shown.length, groups.length) / Math.max(groups.length, 1));
  return (
    <div className="panel fill" style={{ overflow: "auto" }} tabIndex={0} role="region" aria-label="Network map of sites and products">
      <div className="small muted">Sites with at least one single point of failure (left) and the products they serve (right). Red: no alternative. Click a site.</div>
      <svg viewBox={`0 0 ${width} ${height}`} width="100%" style={{ minWidth: 520, maxWidth: width }} role="img" aria-label="Network of sites and products">
        {shown.map((s, i) =>
          s.dependencies.map((d, k) => {
            const j = groups.indexOf(d.group_id);
            const active = !selected || selected === s.site_id;
            return (
              <line key={`${s.site_id}-${k}`} x1={leftX} y1={sy(i)} x2={rightX} y2={gy(j)}
                stroke={d.single_point ? "var(--danger)" : "var(--muted)"} strokeWidth={d.single_point ? 2 : 1}
                opacity={active ? (d.single_point ? 0.9 : 0.35) : 0.06} />
            );
          }),
        )}
        {shown.map((s, i) => (
          <g key={s.site_id} onClick={() => onSelect(selected === s.site_id ? null : s.site_id)} style={{ cursor: "pointer" }}>
            <circle cx={leftX} cy={sy(i)} r={6} fill={selected === s.site_id ? "var(--brand)" : "var(--panel)"} stroke="var(--brand)" strokeWidth={2} />
            <text x={leftX - 12} y={sy(i) + 4} textAnchor="end" fontSize={11} fill="var(--text)">{s.site_id} {s.name.slice(0, 22)} ({s.country})</text>
          </g>
        ))}
        {groups.map((g, j) => (
          <g key={g}>
            <circle cx={rightX} cy={gy(j)} r={5} fill="var(--brand)" />
            <text x={rightX + 10} y={gy(j) + 4} fontSize={11} fill="var(--text)">{g}</text>
          </g>
        ))}
      </svg>
    </div>
  );
}
