"use client";
// What-if: a site, a whole country or a demand surge (steps 6 and 16).
import { Info } from "@/components/Info";
import { useEffect, useState } from "react";
import { DataTable, Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function WhatIfPage() {
  return (
    <>
      <h1>What-if</h1>
      <WhatIf />
    </>
  );
}

function WhatIf() {
  const { datasetId, asOf } = useSettings();
  const [site, setSite] = useState("S05");
  useEffect(() => {
    // "Stop this site…" links from the dependencies page pass ?site=S16
    const preset = new URLSearchParams(window.location.search).get("site");
    if (preset) setSite(preset);
  }, []);
  const [months, setMonths] = useState(6);
  const [kind, setKind] = useState<"site" | "country" | "demand">("site");
  const [country, setCountry] = useState("CN");
  const [surge, setSurge] = useState(40);
  const sites = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/tables/{table}", { params: { path: { dataset_id: datasetId, table: "sites" } } })),
    [datasetId],
  );
  const w = useApi(
    async () =>
      unwrap(await api.POST("/datasets/{dataset_id}/what-if", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } }, body: kind === "site" ? { site_id: site, months, demand_increase_pct: 0 } : kind === "country" ? { country, months, demand_increase_pct: 0 } : { demand_increase_pct: surge, months } })),
    [datasetId, asOf, site, months, kind, country, surge],
  );
  return (
    <>
      <div className="row" style={{ marginBottom: 10 }}>
        {(
          [
            ["site", "One site stops", "what_if"],
            ["country", "A whole country stops", "scenario_country"],
            ["demand", "Demand rises", "scenario_demand"],
          ] as const
        ).map(([k, label, info]) => (
          <span key={k}>
            <button className={`chip ${kind === k ? "on" : ""}`} aria-pressed={kind === k} onClick={() => setKind(k)}>{label}</button>
            <Info k={info} />
          </span>
        ))}
      </div>
      <div className="row">
        {kind === "site" && (
          <label>Site<br />
            <select value={site} onChange={(e) => setSite(e.target.value)} style={{ minWidth: 320 }}>
              {(sites.data ?? []).map((s) => <option key={String(s.site_id)} value={String(s.site_id)}>{String(s.site_id)} {String(s.name)} ({String(s.country)})</option>)}
            </select>
          </label>
        )}
        {kind === "country" && (
          <label>Country<br />
            <select value={country} onChange={(e) => setCountry(e.target.value)}>
              {[...new Set((sites.data ?? []).map((s) => String(s.country)))].sort().map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
        )}
        {kind === "demand" && (
          <label>Demand increase (%)<br />
            <input type="number" min={5} max={300} step={5} value={surge} onChange={(e) => setSurge(Math.max(5, Number(e.target.value) || 5))} style={{ width: 100 }} />
          </label>
        )}
        <label>{kind === "demand" ? "For (months)" : "Stops for (months)"}<br />
          <input type="number" min={1} max={36} value={months} onChange={(e) => setMonths(Math.max(1, Number(e.target.value) || 1))} style={{ width: 90 }} />
        </label>
      </div>
      <p className="small muted">
        Assumptions: stopped sites stay registered; other sites keep their current capacity; stock lasts on-hand stock / (normal demand × (lost share + demand increase)).<Info k="what_if" />
      </p>
      <Loading error={w.error} loading={w.loading && !w.data} />
      {w.data && (
        w.data.affected.length === 0 ? <p className="muted">No product group loses supply: this site has no volume share anywhere.</p> : (
          <>
            <div className="tiles">
              <Tile label="Groups losing supply" value={w.data.affected.length} info="what_if" />
              <Tile label="Shortage expected" value={w.data.affected.filter((a) => a.shortage_expected).length} info="gap_months" />
              <Tile label="Tender contracts at risk" value={w.data.tenders_at_risk.length} info="tenders_at_risk" />
            </div>
            <div className="cols wide-left">
              <div className="box">
                <h2>Products losing supply</h2>
                <DataTable fill info={{ "Gap (months)": "gap_months", "Final class": "final_class", "Supply risk": "supply_risk" }} rows={w.data.affected.map((a) => ({
                  Group: a.group_id, "Active substance": a.inn, "Supply lost %": a.lost_share_pct, Steps: a.steps.join(", "),
                  "Stock lasts (months)": a.cover_months === null ? "no data" : a.cover_months.toFixed(1), "Gap (months)": a.gap_months.toFixed(1),
                  "Shortage expected": a.shortage_expected ? "⚠️ yes" : "no", "Final class": `${a.class_before} → ${a.class_after}`,
                  "Supply risk": `${a.supply_before} → ${a.supply_after}`, Countries: a.countries.join(", "),
                }))} />
                {w.data.registered_only.length > 0 && <p className="small muted" style={{ margin: 0 }}>Registered here but with no volume (backup only): {w.data.registered_only.join(", ")}.</p>}
              </div>
              <div className="box">
                <h2>Tender contracts at risk<Info k="tenders_at_risk" /></h2>
                {w.data.countries_at_risk.length > 0 && <p className="small" style={{ margin: 0 }}><b>Countries at risk:</b> {w.data.countries_at_risk.join(", ")}</p>}
                {w.data.tenders_at_risk.length > 0 ? (
                  <DataTable fill rows={w.data.tenders_at_risk.map((t) => ({
                    Group: t.product_group_id, Country: t.country, Customer: t.customer_id, "Share %": t.share_of_country_volume_pct,
                    Penalty: t.penalty_clause, "Stock obligation": t.stock_obligation_months, "Gap (months)": Number(t.gap_months).toFixed(1),
                  }))} />
                ) : <p className="muted">No tender at risk: stock bridges the period.</p>}
              </div>
            </div>
          </>
        )
      )}
    </>
  );
}
