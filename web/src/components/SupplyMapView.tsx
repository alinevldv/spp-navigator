"use client";
// Interactive supply chain map (SC-MAP, SC-01..SC-04): steps left to right, sites inside.
// Click a site to see its location, share, status and vulnerabilities. Red = open, unmitigated
// vulnerability; dashed = not active or only submitted for approval.
import { useState } from "react";
import type { MapSite, SupplyMap } from "@/lib/api";
import { Info } from "./Info";

export function SupplyMapView({ map }: { map: SupplyMap }) {
  const [selected, setSelected] = useState<string | null>(null);
  if (!map.steps.length) return <p className="muted">No supply chain recorded for this group.</p>;
  const all = map.steps.flatMap((step) => step.sites.map((site, i) => ({ step, site, key: `${step.step_code}-${site.site_id}-${i}` })));
  const current = all.find((x) => x.key === selected);
  return (
    <>
      <p className="small muted">
        Each column is one step of the supply chain<Info k="supply_map" /> · Red border: open vulnerability without
        mitigation<Info k="map_vulnerable" /> · Dashed: not active, or only submitted for approval<Info k="map_inactive" /> ·
        Bar: share of the step&apos;s volume<Info k="volume_share" /> · Click a site for details.
      </p>
      <div className="map">
        {map.steps.map((step) => (
          <div className="step" key={step.step_code}>
            <h4>{step.step_name}</h4>
            {step.sites.map((site, i) => {
              const key = `${step.step_code}-${site.site_id}-${i}`;
              const inactive = site.active === false || site.approval_status === "submitted";
              return (
                <button
                  key={key}
                  className={`site ${site.vulnerable ? "vulnerable" : ""} ${inactive ? "inactive" : ""} ${selected === key ? "selected" : ""}`}
                  onClick={() => setSelected(selected === key ? null : key)}
                  aria-pressed={selected === key}
                >
                  {site.volume_share_pct !== null && site.volume_share_pct !== undefined && (
                    <span className="share">{site.volume_share_pct}%</span>
                  )}
                  <b>{site.site_id}</b> {site.name}
                  <div className="small muted">{site.city}, {site.country} · {site.material}</div>
                  {site.volume_share_pct !== null && site.volume_share_pct !== undefined && (
                    <div className="bar"><span style={{ width: `${Math.min(100, site.volume_share_pct)}%` }} /></div>
                  )}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      {current && <SiteDetail site={current.site} stepName={current.step.step_name} />}
      {map.unplaced_vulnerabilities.length > 0 && (
        <div className="alert warn">{map.unplaced_vulnerabilities.length} vulnerability record(s) name a site that could not be identified.</div>
      )}
    </>
  );
}

function SiteDetail({ site, stepName }: { site: MapSite; stepName: string }) {
  const status = [
    site.approval_status,
    site.active === false ? `not active${site.activation_time_days ? `, ${site.activation_time_days} days to activate` : ""}` : "active",
    site.single_source ? "single source" : "",
  ].filter(Boolean);
  return (
    <div className="panel">
      <h3 style={{ marginTop: 0 }}>{site.site_id} {site.name}</h3>
      <div className="kv">
        <div>Step</div><div>{stepName}</div>
        <div>Location</div><div>{site.city}, {site.country}</div>
        <div>Material</div><div>{site.material}</div>
        <div>Share of the step&apos;s volume<Info k="volume_share" /></div><div>{site.volume_share_pct ?? "–"}{site.volume_share_pct !== null ? "%" : ""}</div>
        <div>Status</div><div>{status.join(", ")}</div>
      </div>
      {site.vulnerabilities.length > 0 && (
        <>
          <h3>Vulnerabilities and dependencies<Info k="sc_c4" /></h3>
          <ul>
            {site.vulnerabilities.map((v) => (
              <li key={v.vulnerability_id}>
                <b>{v.vulnerability_id} {v.type}</b> ({v.status}): {v.description}
                {v.mitigation ? ` Mitigation: ${v.mitigation}` : " No mitigation recorded."}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
