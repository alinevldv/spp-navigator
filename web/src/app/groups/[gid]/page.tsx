"use client";
// Product page: the three scores with their "why" (rule | inputs | result), details, history, measures, map.
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { Info } from "@/components/Info";
import { SupplyMapView } from "@/components/SupplyMapView";
import { Badge, DataTable, Loading, Tabs, show } from "@/components/ui";
import { api, unwrap, type GroupResult, type WhyEntry } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const TABS = ["Patient impact", "Supply chain risk", "Final class", "Sensitivity", "Stock outlook", "Recovery", "Supply chain map", "Product details", "Shortage history", "Measures"] as const;
type Tab = (typeof TABS)[number];
type Inputs = Record<string, unknown>;

export default function GroupPage() {
  const { gid } = useParams<{ gid: string }>();
  const router = useRouter();
  const { datasetId, asOf } = useSettings();
  const [tab, setTab] = useState<Tab>("Patient impact");
  const path = { dataset_id: datasetId, gid };
  const result = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}", { params: { path, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  const r = result.data;
  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Product</h1>
        <GroupPicker value={gid} onChange={(g) => router.push(`/groups/${g}`)} />
      </div>
      <Loading error={result.error} loading={result.loading && !r} />
      {r && (
        <>
          {r.crisis_actions.length > 0 && (
            <div className="alert error" role="note">
              <span className="badge HIGH">crisis</span> In {r.crisis_actions.join(", ")}: deadlines are on the <Link href="/crisis">Crisis board</Link>.
            </div>
          )}
          <div><b>{r.inn} · {r.pharmaceutical_form}</b> <span className="small muted">ATC {r.atc} · {r.routes.join(", ")} · products: {r.product_ids.join(", ")}</span></div>
          {!r.in_scope ? (
            <div className="alert warn"><Badge level="OUT OF SCOPE" /><Info k="out_of_scope" /> No SPP needed: {r.scope_reason}.</div>
          ) : (
            <InScope r={r} tab={tab} setTab={setTab} onChanged={result.reload} />
          )}
        </>
      )}
    </>
  );
}

function InScope({ r, tab, setTab, onChanged }: { r: GroupResult; tab: Tab; setTab: (t: Tab) => void; onChanged: () => void }) {
  const why = r.why;
  const issues = r.completeness_issues ?? [];
  return (
    <>
      <div className="scores">
        <div className="panel">Patient impact<Info k="patient_impact" /><br /><Badge level={r.pi3} /></div>
        <div className="panel">Supply chain risk<Info k="supply_risk" /><br /><Badge level={r.sc_level} /></div>
        <div className="panel">Final classification<Info k="final_class" /><br /><Badge level={r.final_class} /></div>
      </div>
      {r.needs_review && <ReviewPanel r={r} onDecided={onChanged} />}
      {issues.length > 0 && (
        <div className="alert error">
          <b>Export blocked</b><Info k="export_blocked" /> until these are filled in or justified:
          <ul>{issues.map((i) => <li key={i}>{i}</li>)}</ul>
        </div>
      )}
      <div className="small muted">In scope: {r.scope_reason}<Info k="in_scope" /> · <Link href={`/plan?group=${r.product_group_id}`}>Fill in the plan</Link> · <Link href={`/export?group=${r.product_group_id}`}>Export this SPP</Link></div>
      <Tabs tabs={[...TABS]} value={tab} onChange={setTab} />
      <div className="fill" tabIndex={0} role="region" aria-label={tab}>
      {tab === "Patient impact" && <PatientImpact r={r} />}
      {tab === "Supply chain risk" && <SupplyRisk r={r} />}
      {tab === "Final class" && (
        <>
          <WhyRow entry={why.final} result={<Badge level={r.final_class} />} />
          <p className="small muted">The higher the risk level, the more detail and documentation the plan needs.<Info k="levels" /></p>
        </>
      )}
      {tab === "Sensitivity" && <Sensitivity gid={r.product_group_id} />}
      {tab === "Stock outlook" && <StockOutlook gid={r.product_group_id} />}
      {tab === "Recovery" && <RecoveryTab gid={r.product_group_id} />}
      {tab === "Supply chain map" && <GroupMap gid={r.product_group_id} />}
      {tab === "Product details" && <Details gid={r.product_group_id} />}
      {tab === "Shortage history" && <History gid={r.product_group_id} />}
      {tab === "Measures" && <Measures r={r} />}
      </div>
    </>
  );
}

// Which explanation goes with each rule's "why" row.
const RULE_INFO: Record<string, string> = {
  "R-PI-1": "pi1", "R-PI-2": "pi2", "R-PI-3": "patient_impact", "R-SC-1": "structural",
  "R-SC-2": "notifications", "R-SC-3": "supply_risk", "R-FC-1": "final_class", "R-MM-1": "measures",
};

// Q2: a reviewer records the supply chain level for a case EMA's text does not define (step 12).
function ReviewPanel({ r, onDecided }: { r: GroupResult; onDecided: () => void }) {
  const { datasetId, asOf, user } = useSettings();
  const [level, setLevel] = useState<"HIGH" | "MEDIUM" | "LOW">((r.sc_level_computed ?? "MEDIUM") as "HIGH" | "MEDIUM" | "LOW");
  const [reason, setReason] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  const status = r.review_status ?? "open";
  const decision = r.review_decision as { decided_level?: string; user?: string; reason?: string; decided_at?: string } | null;
  async function decide() {
    const res = await api.POST("/datasets/{dataset_id}/groups/{gid}/review-decision", {
      params: { path: { dataset_id: datasetId, gid: r.product_group_id }, query: { as_of: asOf } },
      body: { decided_level: level, reason, user },
    });
    if (res.error) {
      const detail = (res.error as { detail?: { problems?: string[] } | string }).detail;
      setProblems(typeof detail === "object" && detail?.problems ? detail.problems : ["Decision not recorded."]);
    } else {
      setProblems([]);
      setReason("");
      onDecided();
    }
  }
  return (
    <div className={`alert ${status === "decided" ? "ok" : "warn"}`}>
      <b>{status === "decided" ? "Reviewed." : status === "reopened" ? "Review reopened." : "Needs review."}</b>
      <Info k="needs_review" /> {r.why.review?.summary ?? r.why.sc_level.summary}
      {status === "decided" && decision && (
        <div className="small">
          Rules gave {r.sc_level_computed}; decided {decision.decided_level}<Info k="review_decision" />
        </div>
      )}
      {status !== "decided" && (
        <div style={{ marginTop: 10 }}>
          <div className="row">
            <label>Supply chain risk you decide<Info k="review_decision" /><br />
              <select value={level} onChange={(e) => setLevel(e.target.value as "HIGH" | "MEDIUM" | "LOW")}>
                {["HIGH", "MEDIUM", "LOW"].map((l) => <option key={l}>{l}</option>)}
              </select>
            </label>
            <label style={{ flex: 1, minWidth: 240 }}>Reason (required)<br />
              <input value={reason} onChange={(e) => setReason(e.target.value)} style={{ width: "100%" }}
                placeholder="Why this level fits the evidence" />
            </label>
            <button onClick={decide} disabled={!user}>Record decision</button>
          </div>
          {!user && <div className="small">Enter your name in the sidebar to decide.</div>}
          {problems.length > 0 && <ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
        </div>
      )}
    </div>
  );
}

function WhyRow({ entry, result, children }: { entry: WhyEntry; result: ReactNode; children?: ReactNode }) {
  return (
    <div className="why">
      <div><div className="rule">{entry.name || entry.rule}{RULE_INFO[entry.rule] && <Info k={RULE_INFO[entry.rule]} />}</div></div>
      <div>{entry.summary}{children}</div>
      <div>{result}</div>
    </div>
  );
}

function PatientImpact({ r }: { r: GroupResult }) {
  const pi1 = r.why.pi1.inputs as Inputs;
  const union = pi1.union_list as Inputs;
  const pi2 = r.why.pi2.inputs as Inputs;
  const window = pi2.window as string[];
  const excluded = pi2.excluded_restricted as unknown[];
  const shares = Object.entries(pi2.by_country as Record<string, number>).sort((a, b) => b[1] - a[1]);
  return (
    <>
      <WhyRow entry={r.why.pi1} result={<Badge level={r.pi1} />}>
        <div className="small muted">
          Product routes: {(pi1.routes as string[]).join(", ")} · Union list routes for {r.atc}: {(union.entry_routes as string[]).join(", ") || "not listed"}
        </div>
        {(union.matched_routes as string[]).length > 0 && (
          <div className="small muted">{show(union.title)}; entry included on {show(union.included_on)}<Info k="union_list" /></div>
        )}
        {(pi1.national_lists as Inputs[]).map((n, i) => (
          <div key={i} className="small muted">National list: {show(n.list_name)}, {show(n.country)}, version {show(n.version)}<Info k="national_list" /></div>
        ))}
      </WhyRow>
      <WhyRow entry={r.why.pi2} result={<Badge level={r.pi2} />}>
        <div className="small muted">
          Window {window[0]} to {window[1]}, EU-27 only{excluded.length ? `; ${excluded.length} restricted country-months left out` : ""}
        </div>
        <div className="small muted">
          EU share {r.eu_share_pct?.toFixed(1)}%<Info k="eu_share" /> · highest country {r.max_country}{" "}
          {r.max_country_share_pct?.toFixed(1)}%<Info k="max_country_share" />
        </div>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table" style={{ maxWidth: 360, maxHeight: 220, overflowY: "auto", marginTop: 6 }}>
          <table>
            <thead><tr><th>Country</th><th className="num">Share %</th></tr></thead>
            <tbody>{shares.map(([c, s]) => <tr key={c}><td>{c}</td><td className="num">{s.toFixed(1)}</td></tr>)}</tbody>
          </table>
        </div>
      </WhyRow>
      <WhyRow entry={r.why.pi3} result={<Badge level={r.pi3} />}>
        <div className="small muted">How the two scores combine<Info k="matrix" /></div>
      </WhyRow>
    </>
  );
}

function SupplyRisk({ r }: { r: GroupResult }) {
  const structural = r.why.structural.inputs as Inputs;
  const decisions = (r.why.notifications.inputs as Inputs).decisions as Inputs[];
  const vulns = structural.vulnerabilities as Inputs[];
  return (
    <>
      <WhyRow entry={r.why.structural} result={<b>{r.structural ? "structural" : "not structural"}</b>}>
        <ul>{(structural.reasons as string[]).map((x) => <li key={x}>{x}</li>)}</ul>
        <div className="small">
          {(
            [
              ["Few sites", r.sc_c1, "sc_c1"],
              ["All sites in one country", r.sc_c2, "sc_c2"],
              ["High volume at one site", r.sc_c3, "sc_c3"],
              ["Open vulnerability", r.sc_c4, "sc_c4"],
              ["Limited (mitigated only)", r.limited_vulnerabilities, "limited"],
            ] as const
          ).map(([label, met, key]) => (
            <div key={label}>{met ? "✅ met" : "— not met"} · {label}<Info k={key} /></div>
          ))}
        </div>
        {vulns.length > 0 && (
          <div style={{ marginTop: 8 }}>
            <DataTable rows={vulns} columns={["vulnerability_id", "site_id", "step_code", "type", "description", "mitigation", "status"]} />
          </div>
        )}
      </WhyRow>
      <WhyRow entry={r.why.notifications} result={<b>n = {r.notification_count}</b>}>
        <div style={{ marginTop: 6 }}>
          <DataTable rows={decisions.map((d) => ({ event: d.event_id, country: d.country, counted: d.counted ? "✅ counted" : "✗ not counted", reason: d.reason }))} />
        </div>
      </WhyRow>
      <WhyRow entry={r.why.sc_level} result={<Badge level={r.sc_level} />} />
    </>
  );
}

// Which small change would move a score (step 14): EMA's rules rerun on changed inputs.
function Sensitivity({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const s = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/sensitivity", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  if (!s.data) return <Loading error={s.error} loading={s.loading} />;
  return (
    <>
      <p className="small muted">What small change would move one of this product&apos;s scores?<Info k="near_threshold" /></p>
      {s.data.length === 0 ? (
        <div className="alert ok">No small change would move a score: this product is far from every threshold.</div>
      ) : (
        <DataTable
          info={{ "Final class": "final_class" }}
          rows={s.data.map((c) => ({
            "If": c.description,
            Score: `${c.score} ${c.score_before} → ${c.score_after}`,
            "Final class": c.changes_final ? `⚠️ ${c.final_before} → ${c.final_after}` : `${c.final_before} (unchanged)`,
            Near: c.near ? "yes" : "no (larger change)",
          }))}
        />
      )}
    </>
  );
}

// Early detection (M-02): this product's stock status from the early-warning page (step 17).
function StockLine({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const w = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/early-warning", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const s = w.data?.stock.find((x) => x.group_id === gid);
  if (!s) return null;
  const cls = s.level === "red" ? "error" : s.level === "amber" ? "warn" : "ok";
  return (
    <div className={`alert ${cls}`}>
      Stock: {s.cover_months.toFixed(1)} months of cover against a {s.target_months.toFixed(1)}-month target
      ({s.level})<Info k="stock_warning" />; with seasonal demand about {s.seasonal_cover_months?.toFixed(1) ?? "—"} months
      <Info k="seasonal_outlook" />. <Link href="/early-warning">All early warnings</Link>
    </div>
  );
}

// The fastest ways back after a disruption (step 18).
function RecoveryTab({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const rec = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/recovery", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  if (!rec.data) return <Loading error={rec.error} loading={rec.loading} />;
  return (
    <>
      <h3>Recovery options<Info k="recovery_options" /></h3>
      {rec.data.options.length === 0 ? (
        <div className="alert warn">No alternative site is registered, submitted or named for this product.</div>
      ) : (
        <DataTable
          rows={rec.data.options.map((o) => ({
            Option: o.kind,
            Site: o.site_id ? `${o.site_id} ${o.name}` : "a new site",
            Country: o.country,
            Step: o.step_code || "not stated",
            "Time to supply": o.activation_days === null || o.activation_days === undefined ? "unknown" : `${o.activation_days} days`,
            Source: o.source,
          }))}
        />
      )}
      <h3>Measures used in past shortages</h3>
      {rec.data.past_mitigations.length === 0 ? (
        <p className="muted">No shortage recorded for this product.</p>
      ) : (
        <DataTable
          rows={rec.data.past_mitigations.map((p) => ({
            "Mitigation (ESMP code)": p.code,
            Shortages: p.events.join(", "),
            "Average shortage length": p.average_duration_days === null || p.average_duration_days === undefined ? "" : `${Math.round(p.average_duration_days)} days`,
          }))}
        />
      )}
    </>
  );
}

function GroupMap({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const m = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/supply-map", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  return <>{m.data ? <SupplyMapView map={m.data} /> : <Loading error={m.error} loading={m.loading} />}</>;
}

function Details({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const d = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/details", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  if (!d.data) return <Loading error={d.error} loading={d.loading} />;
  return (
    <>
      {d.data.products.map((p) => {
        const mah = (p.mah ?? {}) as Inputs;
        const packs = Object.entries((p.pack_sizes ?? {}) as Record<string, string[]>);
        const fields: [string, unknown][] = [
          ["Active substance(s)", p.inn], ["Strength", p.strength], ["Pharmaceutical form", p.pharmaceutical_form],
          ["Route(s)", p.routes], ["ATC", p.atc], ["Therapeutic indication(s)", p.therapeutic_indication],
          ["Procedure", p.ma_procedure], ["MA number(s)", p.ma_numbers], ["Member States involved", p.member_states_involved],
          ["Markets", p.markets], ["Legal status", p.legal_status_by_country],
          ["MAH", `${show(mah.name)}, ${show(mah.address)}`],
          ["Contact (iSPOC)", [mah.ispoc_name, mah.ispoc_email, mah.ispoc_phone].filter(Boolean).join(" · ")],
          ["Pack sizes", packs.map(([c, v]) => `${c}: ${v.join(", ")}`).join("; ")],
        ];
        return (
          <div className="panel" key={String(p.product_id)} style={{ marginBottom: 12 }}>
            <h3 style={{ marginTop: 0 }}>{show(p.trade_name)} <span className="small muted">({show(p.product_id)}, RIM {show(p.rim_product_code)})</span></h3>
            <div className="kv">{fields.map(([k, v]) => [<div key={`k${k}`}>{k}</div>, <div key={`v${k}`}>{show(v)}</div>])}</div>
          </div>
        );
      })}
    </>
  );
}

function History({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const h = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/shortage-history", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  if (!h.data) return <Loading error={h.error} loading={h.loading} />;
  return (
    <>
    <h3>Shortage history<Info k="shortage_history" /></h3>
    <DataTable
      info={{ Counted: "notifications", "In SPP history": "in_history_window" }}
      rows={h.data.map((e) => ({
        Event: e.event_id, Start: e.start_date, End: e.end_date ?? "open", Days: e.duration_days, Status: e.status,
        "Root cause": e.root_cause_code, "Point in chain": e.point_in_supply_chain_code, Mitigation: e.mitigation_codes,
        "Notified to": e.notifications.map((n) => `${n.country} ${n.counted ? "✅" : "✗"}`).join(", "),
        Counted: e.counted_notifications, "In SPP history": e.in_history_window ? "yes" : "no", Notes: e.notes,
      }))}
    />
    </>
  );
}

function Measures({ r }: { r: GroupResult }) {
  const inputs = r.why.completeness.inputs as Inputs;
  const measures = inputs.measures as Inputs[];
  const crisis = inputs.crisis_list as Inputs | null;
  return (
    <>
      <StockLine gid={r.product_group_id} />
      <h3>Shortage management measures<Info k="measures" /></h3>
      <DataTable
        rows={measures.map((m) => ({
          Measure: m.measure_code,
          "In place": m.in_place === null ? "not answered" : m.in_place ? "yes" : "no",
          Description: m.description,
          Procedure: m.procedure_id,
        }))}
      />
      <p className="small muted">
        Final class {r.final_class}: {r.final_class === "LOW" ? "yes/no is enough." : "each measure needs a description or, for M-02 to M-04, a company procedure."}
      </p>
      {crisis && (<><h3>Crisis-list block<Info k="crisis_list" /></h3><DataTable rows={Object.entries(crisis).map(([Field, Value]) => ({ Field, Value }))} /></>)}
      {(r.data_gaps ?? []).length > 0 && (
        <><h3>Data gaps with justification<Info k="data_gaps" /></h3><DataTable rows={r.data_gaps ?? []} /></>
      )}
    </>
  );
}

// Stock outlook (step 46): month by month from planned receipts and seasonal demand.
function StockOutlook({ gid }: { gid: string }) {
  const { datasetId, asOf } = useSettings();
  const p = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/projection", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, gid, asOf],
  );
  if (p.loading && !p.data) return <Loading error={p.error} loading />;
  if (!p.data) return <p className="muted">No stock position recorded for this product.<Info k="projection" /></p>;
  const d = p.data;
  const max = Math.max(1, ...d.months.map((m) => Math.max(m.start_units + m.receipts, m.demand)));
  return (
    <>
      <p className="small" style={{ margin: "4px 0" }}>
        On hand {d.on_hand.toLocaleString()} units · average demand {d.monthly_demand.toLocaleString()} a month · target {d.target_months} months of cover<Info k="projection" />
        {d.first_stockout ? <b style={{ color: "var(--high)" }}> · stock runs out in {d.first_stockout} ({d.short_units.toLocaleString()} units short)</b>
          : d.first_below_target ? <b style={{ color: "var(--medium)" }}> · below target from {d.first_below_target}</b> : <span> · stock lasts the whole period</span>}
      </p>
      <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Stock outlook">
        <table className="compact">
          <thead><tr><th>Month</th><th className="num">Receipts</th><th className="num">Demand</th><th className="num">Stock at end</th><th className="num">Cover (months)</th><th className="num">Short</th><th style={{ width: "30%" }}><span className="sr-only">Stock bar</span></th></tr></thead>
          <tbody>
            {d.months.map((m) => (
              <tr key={m.month}>
                <td>{m.month}</td>
                <td className="num">{m.receipts.toLocaleString()}</td>
                <td className="num">{m.demand.toLocaleString()}</td>
                <td className="num">{m.end_units.toLocaleString()}</td>
                <td className="num">{m.cover_months ?? "—"}</td>
                <td className="num" style={{ color: m.short_units ? "var(--high)" : undefined }}>{m.short_units ? m.short_units.toLocaleString() : ""}</td>
                <td aria-hidden="true">
                  <div className={`stock-bar ${m.short_units ? "out" : m.below_target ? "low" : "ok"}`} style={{ width: `${Math.max(2, (100 * m.end_units) / max)}%` }} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
