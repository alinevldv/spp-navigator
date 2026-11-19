"use client";
// What-if: a site stops for N months; and review triggers (R-G-7).
import { Info } from "@/components/Info";
import { useEffect, useState } from "react";
import { DataTable, Loading, Tabs, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function WhatIfPage() {
  const [tab, setTab] = useState<"What-if: a site stops" | "Review triggers (R-G-7)">("What-if: a site stops");
  return (
    <>
      <h1>What-if and review</h1>
      <Tabs tabs={["What-if: a site stops", "Review triggers (R-G-7)"]} value={tab} onChange={setTab} />
      {tab === "What-if: a site stops" ? <WhatIf /> : <Review />}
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
            <DataTable info={{ "Gap (months)": "gap_months", "Final class": "final_class", "Supply risk": "supply_risk" }} rows={w.data.affected.map((a) => ({
              Group: a.group_id, "Active substance": a.inn, "Supply lost %": a.lost_share_pct, Steps: a.steps.join(", "),
              "Stock lasts (months)": a.cover_months === null ? "no data" : a.cover_months.toFixed(1), "Gap (months)": a.gap_months.toFixed(1),
              "Shortage expected": a.shortage_expected ? "⚠️ yes" : "no", "Final class": `${a.class_before} → ${a.class_after}`,
              "Supply risk": `${a.supply_before} → ${a.supply_after}`, Countries: a.countries.join(", "),
            }))} />
            {w.data.registered_only.length > 0 && <p className="small muted">Registered here but with no volume (backup only): {w.data.registered_only.join(", ")}.</p>}
            {w.data.countries_at_risk.length > 0 && <p><b>Countries at risk:</b> {w.data.countries_at_risk.join(", ")}</p>}
            {w.data.tenders_at_risk.length > 0 && (
              <>
                <h3>Tender contracts at risk (penalty clauses first)<Info k="tenders_at_risk" /></h3>
                <DataTable rows={w.data.tenders_at_risk.map((t) => ({
                  Group: t.product_group_id, Country: t.country, Customer: t.customer_id, "Share of country %": t.share_of_country_volume_pct,
                  "Contract end": t.contract_end, "Penalty clause": t.penalty_clause, "Stock obligation (months)": t.stock_obligation_months,
                  "Gap (months)": t.gap_months,
                }))} />
              </>
            )}
          </>
        )
      )}
    </>
  );
}

function Review() {
  const { datasetId, asOf } = useSettings();
  const [previous, setPrevious] = useState<number | "">("");
  const datasets = useApi(async () => unwrap(await api.GET("/datasets")), []);
  const r = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/review", {
        params: { path: { dataset_id: datasetId }, query: { as_of: asOf, ...(previous === "" ? {} : { previous_id: previous }) } },
      })),
    [datasetId, asOf, previous],
  );
  return (
    <>
      <p className="muted">
        Compare this dataset with an older version and list the plans that need updating.<Info k="review_triggers" />
      </p>
      <label>Compare with<br />
        <select value={previous} onChange={(e) => setPrevious(e.target.value === "" ? "" : Number(e.target.value))}>
          <option value="">Demo changes (fictional)</option>
          {(datasets.data ?? []).filter((d) => d.id !== datasetId).map((d) => <option key={d.id} value={d.id}>Older version: {d.name}</option>)}
        </select>
      </label>
      <Loading error={r.error} loading={r.loading && !r.data} />
      {r.data && (r.data.triggers.length === 0 ? <div className="alert ok">No plan needs updating.</div> : (
        <>
          <div className="tiles" style={{ maxWidth: 260 }}><Tile label="Plans to update" value={new Set(r.data.triggers.map((t) => t.group_id)).size} info="review_triggers" /></div>
          <DataTable rows={r.data.triggers.map((t) => ({ Group: t.group_id, Trigger: t.code, "What changed": t.message }))} />
        </>
      ))}
    </>
  );
}
