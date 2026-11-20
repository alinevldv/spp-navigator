"use client";
// Dashboard: the first page after signing in. The portfolio (in scope by class, or out of scope),
// the risk matrix, what needs doing, and which suppliers still owe an answer. Everything is
// calculated by the API; this page only arranges it.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { FlagTip } from "@/components/FlagTip";
import { Info } from "@/components/Info";
import { RiskMatrix } from "@/components/RiskMatrix";
import { Badge, Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const CLASSES = ["HIGH", "MEDIUM", "LOW"] as const;
type Scope = "in" | "out";

export default function DashboardPage() {
  const { datasetId, asOf } = useSettings();
  const router = useRouter();
  const [scope, setScope] = useState<Scope>("in");
  const [classes, setClasses] = useState<string[]>([...CLASSES]);
  const [country, setCountry] = useState("");
  const [cell, setCell] = useState<{ key: string; groups: string[] } | null>(null);
  const matrix = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/risk-matrix", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/portfolio", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const toggle = (c: string) => setClasses((cs) => (cs.includes(c) ? cs.filter((x) => x !== c) : [...cs, c]));
  const rows = (data?.rows ?? []).filter(
    (r) =>
      (scope === "in" ? r.in_scope && classes.includes(r.final_class) : !r.in_scope) &&
      (!country || r.markets.includes(country)) &&
      (scope === "out" || !cell || cell.groups.includes(r.group)),
  );

  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Portfolio dashboard</h1>
        {data && <span className="small muted">{data.dataset_name} · assessed as of {data.as_of}</span>}
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && data.rows.length === 0 && (
        <div className="alert warn">
          This dataset has no product groups yet. Add them in <Link href="/company-data">Data and governance → Company data</Link>.
        </div>
      )}
      {data && data.rows.length > 0 && (
        <div className="cols dash">
          <div className="box panel" data-tour="portfolio">
            <div className="row filters" data-tour="tiles">
              <div className="segmented" role="group" aria-label="Scope">
                <button className={scope === "in" ? "on" : ""} aria-pressed={scope === "in"} onClick={() => setScope("in")}>
                  In scope <b>{data.summary.in_scope}</b>
                </button>
                <button className={scope === "out" ? "on" : ""} aria-pressed={scope === "out"} onClick={() => (setScope("out"), setCell(null))}>
                  Out of scope <b>{data.summary.out_of_scope}</b>
                </button>
              </div>
              <Info k={scope === "in" ? "in_scope" : "out_of_scope"} />
              {scope === "in" &&
                CLASSES.map((c) => (
                  <button key={c} className={`chip class-chip ${c} ${classes.includes(c) ? "on" : ""}`} onClick={() => toggle(c)} aria-pressed={classes.includes(c)}>
                    {c} <b>{data.summary[c]}</b>
                  </button>
                ))}
              {scope === "in" && <Info k="final_class" />}
              <select aria-label="Marketed in" value={country} onChange={(e) => setCountry(e.target.value)} style={{ marginLeft: "auto" }}>
                <option value="">All countries</option>
                {data.countries.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            {cell && scope === "in" && (
              <p className="small" style={{ margin: 0 }}>
                Showing the {cell.groups.length} group(s) with {cell.key.replace("-", " patient impact × ")} supply risk.{" "}
                <button className="linklike small" onClick={() => setCell(null)}>Show all</button>
              </p>
            )}
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Product groups">
              {scope === "in" ? <InScopeTable rows={rows} country={country} onOpen={(g) => router.push(`/groups/${g}`)} /> : <OutOfScopeTable rows={rows} onOpen={(g) => router.push(`/groups/${g}`)} />}
            </div>
            <p className="small muted" style={{ margin: 0 }}>Click a row to open the product and see why each score was given.</p>
          </div>
          <div className="stack dash-side">
            <div className="box panel matrix-box" data-tour="risk-matrix">
              <h2>Risk matrix<Info k="risk_matrix" /></h2>
              {matrix.data && (
                <RiskMatrix grid={matrix.data} selected={cell?.key ?? null} onSelect={(key, groups) => (setScope("in"), setCell(key ? { key, groups } : null))} />
              )}
            </div>
            <TasksPanel />
            <SuppliersPanel />
          </div>
        </div>
      )}
    </>
  );
}

type Row = Schemas["PortfolioRow"];

function Product({ r }: { r: Row }) {
  return (
    <div className="product-cell">
      <b className="inn">{r.inn}</b>
      <i className="small muted">{r.form}</i>
    </div>
  );
}

function GroupCell({ r }: { r: Row }) {
  return (
    <span className="group-cell">
      <b>{r.group}</b>
      {r.crisis && <span className="badge HIGH crisis-badge" title="In a crisis action: see the Crisis board">crisis</span>}
      {r.near_threshold && <FlagTip title="Near the threshold" lines={r.near_reasons ?? []} k="near_threshold" />}
    </span>
  );
}

function InScopeTable({ rows, country, onOpen }: { rows: Row[]; country: string; onOpen: (g: string) => void }) {
  return (
    <table className="compact dash-table">
      <thead>
        <tr>
          <th>Group</th>
          <th>Active substance</th>
          <th>Final class<Info k="final_class" /><div className="small th-sub">patient × supply<Info k="matrix" /></div></th>
          <th className="num">{country ? `Share ${country} %` : "EU share %"}<Info k="eu_share" /></th>
          <th className="num">Notif.<Info k="notifications" /></th>
          <th className="num">Done<Info k="completeness_meter" /></th>
          <th className="num">Issues<Info k="completeness_issues" /></th>
          <th className="num">Gaps<Info k="data_gaps" /></th>
        </tr>
      </thead>
      <tbody>
        {rows.length === 0 && <tr><td colSpan={8} className="muted">No product group matches the filters.</td></tr>}
        {rows.map((r) => {
          const share = country ? r.share_by_country?.[country] : r.eu_share_pct;
          return (
            <tr key={r.group} className="click" onClick={() => onOpen(r.group)}>
              <td><GroupCell r={r} /></td>
              <td><Product r={r} /></td>
              <td>
                <div className="final-cell">
                  <Badge level={r.final_class} />
                  <span className="small muted" aria-label={`patient impact ${r.patient_impact}, supply risk ${r.supply_risk}`}>
                    {r.patient_impact} × {r.supply_risk}
                  </span>
                </div>
              </td>
              <td className="num" title={country && share === undefined ? "Not counted: market share uses EU countries only" : undefined}>
                {share === undefined || share === null ? "—" : share.toFixed(1)}
              </td>
              <td className="num">{r.notifications ?? ""}</td>
              <td className="num">{r.completeness_pct === null || r.completeness_pct === undefined ? "" : `${r.completeness_pct}%`}</td>
              <td className="num">{r.completeness_issues || ""}</td>
              <td className="num">{r.data_gaps || ""}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function OutOfScopeTable({ rows, onOpen }: { rows: Row[]; onOpen: (g: string) => void }) {
  return (
    <table className="compact dash-table">
      <thead><tr><th>Group</th><th>Active substance</th><th>Why no SPP is needed<Info k="out_of_scope" /></th></tr></thead>
      <tbody>
        {rows.length === 0 && <tr><td colSpan={3} className="muted">No product group is out of scope.</td></tr>}
        {rows.map((r) => (
          <tr key={r.group} className="click" onClick={() => onOpen(r.group)}>
            <td><b>{r.group}</b></td>
            <td><Product r={r} /></td>
            <td>{r.scope_reason}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TasksPanel() {
  const { datasetId, asOf, role } = useSettings();
  const t = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/tasks", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf, role } } })),
    [datasetId, asOf, role],
  );
  const tasks = t.data?.tasks ?? [];
  const count = (p: string) => tasks.filter((x) => x.priority === p).length;
  return (
    <div className="box panel">
      <h2 className="panel-head">
        <span>My tasks{role ? ` · ${role}` : ""}<Info k="tasks" /></span>
        <span className="small">
          <span className="badge prio-0">{count("urgent")} urgent</span> <span className="badge prio-1">{count("soon")} soon</span>{" "}
          <span className="badge prio-2">{count("to do")} to do</span>
        </span>
      </h2>
      <Loading error={t.error} loading={!t.data} />
      <ul className="fill dash-list" tabIndex={0} aria-label="Most urgent tasks">
        {tasks.length === 0 && t.data && <li className="muted small">Nothing to do.</li>}
        {tasks.slice(0, 12).map((x, i) => (
          <li key={`${x.title}-${i}`}>
            <span className={`dot prio-${["urgent", "soon", "to do"].indexOf(x.priority)}`} aria-hidden="true" />
            <Link href={x.link}>{x.title}</Link>
            <span className="small muted"> · {x.detail}</span>
          </li>
        ))}
      </ul>
      <Link href="/tasks" className="small">All {tasks.length} tasks →</Link>
    </div>
  );
}

const NOT_ANSWERED = ["overdue", "never confirmed", "due", "waiting for answer", "no contact"];

function SuppliersPanel() {
  const { datasetId } = useSettings();
  const [order, setOrder] = useState<"missing" | "review" | "site">("missing");
  const o = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/suppliers", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const sites = [...(o.data?.sites ?? [])];
  const rank = (s: (typeof sites)[number]) =>
    order === "missing" ? (NOT_ANSWERED.includes(s.status) ? NOT_ANSWERED.indexOf(s.status) : 10) : order === "review" ? -(s.open_proposals ?? 0) : 0;
  sites.sort((a, b) => rank(a) - rank(b) || a.site_id.localeCompare(b.site_id));
  const answered = sites.filter((s) => s.status === "confirmed").length;
  return (
    <div className="box panel">
      <h2 className="panel-head">
        <span>Supplier answers<Info k="suppliers" /></span>
        <select aria-label="Sort suppliers" value={order} onChange={(e) => setOrder(e.target.value as typeof order)}>
          <option value="missing">Unanswered first</option>
          <option value="review">To review first</option>
          <option value="site">By site</option>
        </select>
      </h2>
      <Loading error={o.error} loading={!o.data} />
      {o.data && <div className="small muted">{answered} of {sites.length} confirmed · {o.data.open_proposals} change(s) to review</div>}
      <ul className="fill dash-list" tabIndex={0} aria-label="Suppliers">
        {o.data && sites.length === 0 && <li className="muted small">No external suppliers in this dataset.</li>}
        {sites.map((s) => (
          <li key={s.site_id} className="supplier-line">
            <b>{s.site_id}</b>
            <span className="truncate">{s.name}</span>
            {(s.open_proposals ?? 0) > 0 ? (
              <span className="badge prio-1">{s.open_proposals} to review</span>
            ) : (
              <span className={`badge ${s.status === "confirmed" ? "LOW" : s.status === "overdue" ? "prio-0" : "prio-2"}`}>{s.status}</span>
            )}
          </li>
        ))}
      </ul>
      <Link href="/suppliers" className="small">Open supplier confirmations →</Link>
    </div>
  );
}
