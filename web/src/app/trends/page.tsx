"use client";
// Trends (PLAN.md step 51): delivery performance by month and product, and the class history.
import Link from "next/link";
import { Info } from "@/components/Info";
import { MiniChart } from "@/components/MiniChart";
import { Badge, Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const CLASSES = ["HIGH", "MEDIUM", "LOW", "OUT OF SCOPE"];

export default function TrendsPage() {
  const { datasetId, asOf } = useSettings();
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/trends", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const months = data?.delivery_months ?? [];
  const last3 = months.slice(-3), prev3 = months.slice(-6, -3);
  const rate = (ms: typeof months, k: "delivered" | "on_time") => {
    const o = ms.reduce((n, m) => n + m.ordered, 0);
    return o ? Math.round((1000 * ms.reduce((n, m) => n + m[k], 0)) / o) / 10 : null;
  };
  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Trends<Info k="trends" /></h1>
        <span className="small muted">From the deliveries data · <Link href="/company-data?table=deliveries">see or import deliveries</Link></span>
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && months.length === 0 && <p className="muted">No deliveries recorded yet.</p>}
      {data && months.length > 0 && (
        <>
          <div className="tiles">
            <Tile label="Fill rate, last 3 months" value={`${rate(last3, "delivered") ?? "—"}%`} />
            <Tile label="…the 3 months before" value={`${rate(prev3, "delivered") ?? "—"}%`} />
            <Tile label="On time in full, last 3 months" value={`${rate(last3, "on_time") ?? "—"}%`} />
            <Tile label="Backorders, last 3 months" value={last3.reduce((n, m) => n + m.backorders, 0).toLocaleString()} />
          </div>
          <div className="cols">
            <div className="stack">
              <div className="box panel">
                <h2 style={{ margin: 0 }}>Fill rate by month (%)</h2>
                <MiniChart kind="line" unit="%" label="Fill rate by month" points={months.map((m) => ({ label: m.month, value: m.fill_rate_pct }))} />
              </div>
              <div className="box panel">
                <h2 style={{ margin: 0 }}>Backorders by month (units)</h2>
                <MiniChart kind="bar" unit="" label="Backorders by month" points={months.map((m) => ({ label: m.month, value: m.backorders }))} />
              </div>
            </div>
            <div className="stack">
              <div className="box panel">
                <h2 style={{ margin: 0 }}>Products, lowest fill rate first</h2>
                <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Delivery by product">
                  <table className="compact">
                    <thead><tr><th>Product</th><th className="num">Fill, last 3</th><th className="num">Before</th><th className="num">On time in full</th><th className="num">Backorders</th></tr></thead>
                    <tbody>
                      {data.delivery_groups.map((g) => (
                        <tr key={g.group_id}>
                          <td><Link href={`/groups/${g.group_id}`}><b>{g.group_id}</b></Link> {g.inn}</td>
                          <td className="num" style={{ color: (g.fill_rate_last3 ?? 100) < 95 ? "var(--high)" : undefined }}>{g.fill_rate_last3 ?? "—"}%</td>
                          <td className="num">{g.fill_rate_prev3 ?? "—"}%</td>
                          <td className="num">{g.otif_last3 ?? "—"}%</td>
                          <td className="num">{g.backorders_last3.toLocaleString()}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
              <div className="box panel">
                <h2 style={{ margin: 0 }}>Risk classes over 12 months</h2>
                <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Class history">
                  <table className="compact">
                    <thead><tr><th>Month</th>{CLASSES.map((c) => <th key={c} className="num">{c === "OUT OF SCOPE" ? "Out" : c}</th>)}</tr></thead>
                    <tbody>
                      {data.class_months.map((m) => (
                        <tr key={m.month}><td>{m.month}</td>{CLASSES.map((c) => <td key={c} className="num">{m.counts[c] ?? 0}</td>)}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="small" style={{ margin: 0 }}>
                  {data.class_changes.length === 0 ? "No product changed class in this period." : data.class_changes.map((c) => (
                    <span key={`${c.group_id}-${c.month}`}>{c.group_id} {c.inn}: <Badge level={c.from} /> → <Badge level={c.to} /> in {c.month}. </span>
                  ))}
                </p>
              </div>
            </div>
          </div>
          <details className="small">
            <summary>Monthly figures as a table</summary>
            <table className="compact">
              <thead><tr><th>Month</th><th className="num">Ordered</th><th className="num">Delivered</th><th className="num">Fill rate</th><th className="num">On time in full</th><th className="num">Backorders</th></tr></thead>
              <tbody>{months.map((m) => <tr key={m.month}><td>{m.month}</td><td className="num">{m.ordered.toLocaleString()}</td><td className="num">{m.delivered.toLocaleString()}</td><td className="num">{m.fill_rate_pct}%</td><td className="num">{m.otif_pct}%</td><td className="num">{m.backorders.toLocaleString()}</td></tr>)}</tbody>
            </table>
          </details>
        </>
      )}
    </>
  );
}
