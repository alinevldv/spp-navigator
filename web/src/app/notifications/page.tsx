"use client";
// Notification assistant (PLAN.md step 54): when each authority must be told, drafts from the tool's
// data, and a record of what a person sent. It never sends anything; the API does every calculation.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const STATUS_BADGE: Record<string, string> = { overdue: "HIGH", "due soon": "MEDIUM", planned: "LOW", notified: "OUT", cancelled: "OUT" };

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

export default function NotificationsPage() {
  const { datasetId, asOf, user } = useSettings();
  const query = { as_of: asOf };
  const data = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/notifications", { params: { path: { dataset_id: datasetId }, query } })), [datasetId, asOf]);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [pick, setPick] = useState({ event_id: "", country: "" });
  const [unknown, setUnknown] = useState<string[]>([]);
  const [alternatives, setAlternatives] = useState("");
  const [draft, setDraft] = useState<Schemas["DraftOut"] | null>(null);
  const [sent, setSent] = useState({ notified_on: asOf, authority_reference: "" });
  const [actionSent, setActionSent] = useState<Record<string, string>>({});

  const d = data.data;
  const draftBody = { ...pick, not_yet_known: unknown, alternatives };

  async function makeDraft(event_id = pick.event_id, country = pick.country, marked = unknown) {
    setPick({ event_id, country });
    const r = await api.POST("/datasets/{dataset_id}/notifications/draft", {
      params: { path: { dataset_id: datasetId }, query },
      body: { event_id, country, not_yet_known: marked, alternatives },
    });
    if (r.error || !r.data) return setMsg({ ok: false, text: problem(r.error) });
    setDraft(r.data);
  }
  function markUnknown(label: string) {
    const next = unknown.includes(label) ? unknown.filter((u) => u !== label) : [...unknown, label];
    setUnknown(next);
    void makeDraft(pick.event_id, pick.country, next);
  }
  async function download(format: "docx" | "csv") {
    const { data: blob, error, response } = await api.POST("/datasets/{dataset_id}/notifications/draft-file", {
      params: { path: { dataset_id: datasetId }, query: { ...query, format } },
      body: draftBody,
      parseAs: "blob",
    });
    if (error || !blob) return setMsg({ ok: false, text: `Download failed (${response.status})` });
    const name = /filename="([^"]+)"/.exec(response.headers.get("content-disposition") ?? "")?.[1] ?? `notification.${format}`;
    const url = URL.createObjectURL(blob as Blob);
    Object.assign(document.createElement("a"), { href: url, download: name }).click();
    URL.revokeObjectURL(url);
  }
  async function record() {
    if (!draft) return;
    const r = await api.POST("/datasets/{dataset_id}/notifications/record", {
      params: { path: { dataset_id: datasetId }, query },
      body: { event_id: draft.event_id, country: draft.country, authority: draft.authority, ...sent, user },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Recorded: ${draft.authority} notified of ${draft.event_id} on ${sent.notified_on} (${r.data?.notification_id}).` });
    if (!r.error) setDraft(null);
    data.reload();
  }
  async function actionNotified(a: Schemas["MarketActionOut"]) {
    const r = await api.POST("/datasets/{dataset_id}/market-actions/{market_action_id}/notified", {
      params: { path: { dataset_id: datasetId, market_action_id: a.market_action_id } },
      body: { notified_on: asOf, authority_reference: actionSent[a.market_action_id] ?? "", user },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Recorded: ${a.authority} notified of ${a.market_action_id}.` });
    data.reload();
  }

  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Notification assistant<Info k="notification_assistant" /></h1>
        <span className="small muted">It prepares; you send through the authority&apos;s channel and record it here.</span>
      </div>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <Loading error={data.error} loading={!d} />
      {d && (
        <>
          <p className="small" style={{ margin: 0 }}>
            Notice periods: <b>{d.regime}</b> ({d.regime_source}).{" "}
            {d.new_regulation_applies_from
              ? `The new Regulation's periods apply from ${d.new_regulation_applies_from}.`
              : "The new Regulation's longer periods are switched off until its application date is set."}
          </p>

          <section className="panel" aria-label="Shortages to notify">
            <h2 style={{ margin: 0 }}>Shortages not yet notified everywhere</h2>
            {d.gaps.length === 0 && <p className="muted small">Every open shortage has been notified to every impacted authority.</p>}
            {d.gaps.map((g) => (
              <div key={g.event_id} className="stack" style={{ gap: 4 }} role="group" aria-label={`Shortage ${g.event_id}`}>
                <div>
                  <b>{g.event_id}</b> · <Link href={`/groups/${g.group_id}`}>{g.group_id}</Link> · {g.status} from {g.start_date}
                  {g.crisis && <span className="badge HIGH crisis-badge">crisis: report immediately</span>}
                  {g.notified.length > 0 && <span className="small muted"> · already notified: {g.notified.join(", ")}</span>}
                </div>
                <div className="row" style={{ gap: 4, flexWrap: "wrap" }}>
                  {g.missing.map((m) => (
                    <button key={m.country} className="secondary" onClick={() => makeDraft(g.event_id, m.country)} aria-label={`Draft for ${m.authority} (${m.country})`}>
                      {m.country} · {m.authority}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </section>

          {draft && (
            <section className="panel" aria-label="Draft">
              <h2 style={{ margin: 0 }}>Draft to {draft.authority} ({draft.country}) for {draft.event_id}</h2>
              {draft.ready ? (
                <div className="alert ok" role="note">Ready: every minimum field is filled or marked not yet known.</div>
              ) : (
                <div className="alert warn" role="note">Still missing: {draft.missing_minimum.join(", ")}. Fill them in the data, or mark them not yet known.</div>
              )}
              <div style={{ overflowX: "auto" }}>
                <table aria-label="Draft fields">
                  <thead><tr><th scope="col">Field</th><th scope="col">Value</th><th scope="col">From</th></tr></thead>
                  <tbody>
                    {draft.fields.map((f) => (
                      <tr key={f.label}>
                        <th scope="row">{f.label}{f.minimum ? " *" : ""}</th>
                        <td>
                          {f.label === "Alternatives" ? (
                            <input aria-label="Alternatives" value={alternatives} placeholder="Entered by you" onChange={(e) => setAlternatives(e.target.value)} onBlur={() => makeDraft()} />
                          ) : (
                            f.value || <span className="muted">empty</span>
                          )}
                          {f.minimum && (!f.value || f.value === "not yet known") && (
                            <label className="small" style={{ marginLeft: 8 }}>
                              <input type="checkbox" checked={unknown.includes(f.label)} onChange={() => markUnknown(f.label)} /> not yet known
                            </label>
                          )}
                        </td>
                        <td className="small">{f.source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="small muted" style={{ margin: 0 }}>* minimum field</p>
              <div className="row">
                <button className="secondary" onClick={() => download("docx")}>Download Word (.docx)</button>
                <button className="secondary" onClick={() => download("csv")}>Download field list (.csv)</button>
              </div>
              <div className="row" style={{ alignItems: "end" }}>
                <label className="small">Sent on<br /><input aria-label="Sent on" type="date" value={sent.notified_on} onChange={(e) => setSent({ ...sent, notified_on: e.target.value })} /></label>
                <label className="small">Authority&apos;s reference<br /><input aria-label="Authority's reference" value={sent.authority_reference} onChange={(e) => setSent({ ...sent, authority_reference: e.target.value })} /></label>
                <button onClick={record} disabled={!user || !draft.ready}>Record as sent</button>
              </div>
            </section>
          )}

          <section className="panel" aria-label="Market actions">
            <h2 style={{ margin: 0 }}>Planned market actions</h2>
            <div style={{ overflowX: "auto" }}>
              <table aria-label="Market actions table">
                <thead>
                  <tr>
                    <th scope="col">Action</th><th scope="col">Product</th><th scope="col">Country</th><th scope="col">From</th>
                    <th scope="col">Notify by</th><th scope="col">Status</th><th scope="col">Record</th>
                  </tr>
                </thead>
                <tbody>
                  {d.market_actions.map((a) => (
                    <tr key={a.market_action_id}>
                      <td>{a.market_action_id} · {a.kind}</td>
                      <td>{a.product_id} <span className="small muted">{a.trade_name}</span></td>
                      <td>{a.country} · {a.authority}</td>
                      <td>{a.effective_on}</td>
                      <td>
                        {a.notify_by}
                        <div className="small muted">{a.clock.months} months ({a.clock.regime})</div>
                        {a.clock.warning && <div className="small">{a.clock.warning}</div>}
                        {a.before_notifying.map((b) => <div key={b} className="small"><b>First:</b> {b}</div>)}
                      </td>
                      <td>
                        <span className={`badge ${STATUS_BADGE[a.status] ?? "OUT"}`}>{a.status}</span>
                        {a.days_left !== null && a.status !== "notified" && a.status !== "cancelled" && (
                          <div className="small">{a.days_left < 0 ? `${-a.days_left} days late: notify now` : `${a.days_left} days left`}</div>
                        )}
                      </td>
                      <td>
                        {a.status !== "notified" && a.status !== "cancelled" && (
                          <div className="row" style={{ gap: 4 }}>
                            <input aria-label={`Reference for ${a.market_action_id}`} placeholder="Authority's reference" value={actionSent[a.market_action_id] ?? ""} onChange={(e) => setActionSent({ ...actionSent, [a.market_action_id]: e.target.value })} />
                            <button className="secondary" onClick={() => actionNotified(a)} disabled={!user}>Notified</button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="small muted" style={{ margin: 0 }}>Add or change actions in <Link href="/company-data">Company data</Link> → 7. Notifications.</p>
          </section>

          <div className="cols">
            <section className="panel" aria-label="Follow-ups">
              <h2 style={{ margin: 0 }}>Follow-ups</h2>
              <ul className="small">
                {d.follow_ups.length === 0 && <li className="muted">None.</li>}
                {d.follow_ups.map((f) => (
                  <li key={`${f.event_id}-${f.kind}`}><b>{f.event_id}</b> ({f.group_id}): {f.text}</li>
                ))}
                {d.stock_checks.map((g) => (
                  <li key={g}>Stock of <Link href={`/groups/${g}`}>{g}</Link> is below one month of cover: is this a shortage to notify?</li>
                ))}
              </ul>
            </section>
            <section className="panel" aria-label="National rules">
              <h2 style={{ margin: 0 }}>National rules</h2>
              <p className="small muted" style={{ margin: 0 }}>A national period counts only with its source and who verified it; otherwise the EU rule applies.</p>
              <div style={{ overflowX: "auto", maxHeight: 260 }} tabIndex={0} role="region" aria-label="National rules, scrollable">
                <table aria-label="National rules table">
                  <thead><tr><th scope="col">Country</th><th scope="col">Authority</th><th scope="col">National period</th><th scope="col">Verified</th></tr></thead>
                  <tbody>
                    {d.national_rules.map((r) => (
                      <tr key={r.country}>
                        <td>{r.country}</td>
                        <td>{r.authority}</td>
                        <td>{r.notice_months !== null ? `${r.notice_months} months` : "EU rule"}</td>
                        <td className="small">{r.verified_by ? `${r.verified_by}, ${r.verified_on}` : "not yet"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </>
      )}
    </>
  );
}
