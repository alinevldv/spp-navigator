"use client";
// Crisis board (PLAN.md step 53): crisis and preparedness actions, a countdown per deadline, what each
// product in scope still lacks, and a rehearsal on a copy of the data. The API does every calculation.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const STATUS_BADGE: Record<string, string> = { open: "LOW", "due soon": "HIGH", overdue: "HIGH", submitted: "OUT", "submitted late": "MEDIUM" };
const TYPES = ["public health emergency", "major event", "MSSG-led preparedness", "critical shortage of Union concern"];

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

function left(d: Schemas["CrisisDeadlineOut"]): string {
  if (d.status === "submitted" || d.status === "submitted late") return d.status;
  const h = d.hours_left;
  if (h < 0) return `${Math.abs(h).toFixed(0)} h overdue`;
  return h >= 48 ? `${(h / 24).toFixed(1)} days left` : `${h.toFixed(0)} h left`;
}

export default function CrisisPage() {
  const { datasetId, asOf, user, set } = useSettings();
  const board = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/crisis", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [sent, setSent] = useState<Record<string, string>>({});
  const [action, setAction] = useState({ name: "", action_type: TYPES[0], legal_basis: "", reference: "", launched_on: asOf, reporting_start_month: "", groups: "", atc: "" });
  const [deadline, setDeadline] = useState({ action_id: "", what: "", due_local: "", repeat_days: "", source_reference: "" });
  const query = { as_of: asOf };

  async function submit(d: Schemas["CrisisDeadlineOut"]) {
    const key = `${d.action_id}/${d.deadline_id}`;
    const r = await api.POST("/datasets/{dataset_id}/crisis-actions/{action_id}/deadlines/{deadline_id}/submit", {
      params: { path: { dataset_id: datasetId, action_id: d.action_id, deadline_id: d.deadline_id }, query },
      body: { what_sent: sent[key] ?? "", user },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Recorded: ${d.what}, sent by ${user}.` });
    if (!r.error) setSent({ ...sent, [key]: "" });
    board.reload();
  }
  async function addAction() {
    const split = (s: string) => s.split(/[,; ]+/).filter(Boolean);
    const { groups, atc, ...rest } = action;
    const r = await api.POST("/datasets/{dataset_id}/crisis-actions", {
      params: { path: { dataset_id: datasetId }, query },
      body: { ...rest, action_id: "", routes: "", rehearsal: false, product_group_ids: split(groups), atc_codes: split(atc), user },
    });
    if (r.error || !r.data) return setMsg({ ok: false, text: problem(r.error) });
    setMsg({ ok: true, text: `Crisis action ${r.data.action_id} recorded. Enter its deadlines from the request.` });
    setDeadline({ ...deadline, action_id: r.data.action_id });
    board.reload();
  }
  async function addDeadline() {
    const r = await api.POST("/datasets/{dataset_id}/crisis-actions/{action_id}/deadlines", {
      params: { path: { dataset_id: datasetId, action_id: deadline.action_id }, query },
      body: {
        deadline_id: "",
        owner_role: "SPP coordinator",
        what: deadline.what,
        due_local: deadline.due_local,
        repeat_days: deadline.repeat_days ? Number(deadline.repeat_days) : null,
        source_reference: deadline.source_reference,
        user,
      },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Deadline ${r.data?.deadline_id} added.` });
    board.reload();
  }
  async function rehearse() {
    const r = await api.POST("/datasets/{dataset_id}/crisis-rehearsal", { params: { path: { dataset_id: datasetId }, query }, body: { user } });
    if (r.error || !r.data) return setMsg({ ok: false, text: problem(r.error) });
    setMsg({ ok: true, text: `Rehearsal started on "${r.data.name}", a copy of this dataset, and switched to it. Your real data is untouched.` });
    set({ datasetId: Number(r.data.dataset_id) });
  }

  const d = board.data;
  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Crisis board<Info k="crisis_board" /></h1>
        {d && <span className="small muted">Now: {d.now_local}</span>}
      </div>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <Loading error={board.error} loading={!d} />
      {d && d.actions.length === 0 && (
        <p className="muted">No crisis action recorded. Record one when a request arrives, or practise with a rehearsal.</p>
      )}
      {d?.actions.map((a) => (
        <section key={a.action_id} className="panel" aria-label={`Crisis action ${a.action_id}`}>
          <h2 style={{ margin: 0 }}>
            {a.name} {a.rehearsal && <span className="badge MEDIUM">rehearsal</span>} {!a.active && <span className="badge OUT">not running</span>}
          </h2>
          <p className="small muted" style={{ margin: "4px 0" }}>
            {a.action_type} · {a.legal_basis} · {a.reference} · launched {a.launched_on} · products in scope:{" "}
            {a.groups.map((g, i) => (
              <span key={g}>{i > 0 && ", "}<Link href={`/groups/${g}`}>{g}</Link></span>
            ))}
            {a.forecast_months.length > 0 && <> · forecasts cover {a.forecast_months[0]} to {a.forecast_months[a.forecast_months.length - 1]}</>}
          </p>
          {a.needs_review && <div className="alert error" role="note">{a.review_reason}</div>}
          {a.immediate.map((i) => (
            <div key={i.group_id} className="alert error" role="note">Report {i.group_id} to EMA immediately: {i.why}.</div>
          ))}
          <div style={{ overflowX: "auto" }}>
            <table aria-label={`Deadlines of ${a.action_id}`}>
              <thead>
                <tr>
                  <th scope="col">Due (Brussels time)</th>
                  <th scope="col">What</th>
                  <th scope="col">Status</th>
                  <th scope="col">Who</th>
                  <th scope="col">Set by</th>
                  <th scope="col">Sent</th>
                </tr>
              </thead>
              <tbody>
                {a.deadlines.map((dl) => {
                  const key = `${dl.action_id}/${dl.deadline_id}`;
                  const done = dl.status === "submitted" || dl.status === "submitted late";
                  return (
                    <tr key={dl.deadline_id}>
                      <td>
                        {dl.due_local}
                        {dl.repeat_days ? <div className="small muted">then every {dl.repeat_days} days</div> : null}
                      </td>
                      <td>{dl.what}</td>
                      <td>
                        <span className={`badge ${STATUS_BADGE[dl.status] ?? "OUT"}`}>{dl.status}</span>
                        <div className="small">{left(dl)}</div>
                      </td>
                      <td className="small">{dl.owner_role}</td>
                      <td className="small">{dl.fixed ? `fixed: ${dl.source}` : dl.source}</td>
                      <td className="small">
                        {dl.submissions.map((s) => (
                          <div key={s.submitted_utc}>{s.submitted_local} by {s.submitted_by}{s.on_time ? "" : " (late)"}</div>
                        ))}
                        {!done && a.active && (
                          <div className="row" style={{ gap: 4 }}>
                            <input
                              aria-label={`What was sent for ${dl.what}`}
                              placeholder="What was sent"
                              value={sent[key] ?? ""}
                              onChange={(e) => setSent({ ...sent, [key]: e.target.value })}
                            />
                            <button className="secondary" onClick={() => submit(dl)} disabled={!user || !(sent[key] ?? "").trim()}>
                              Record as sent
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}
      {d && d.products.length > 0 && (
        <section className="panel" aria-label="Products in scope">
          <h2 style={{ margin: 0 }}>What each product in scope still lacks</h2>
          <ul className="small">
            {d.products.map((p) => (
              <li key={p.group_id}>
                <Link href={`/plan?group=${p.group_id}`}><b>{p.group_id}</b></Link> {p.inn}{" "}
                {p.final_class && <span className={`badge ${p.final_class}`}>{p.final_class}</span>}{" "}
                {p.missing.length === 0 ? "ready to export" : `${p.missing.length} item(s): ${p.missing.map((m) => m.replace(`${p.group_id}: `, "")).join("; ")}`}
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="cols">
        <div className="panel">
          <h2 style={{ margin: 0 }}>Record a crisis action</h2>
          <div className="grid4">
            <label className="small">Name<br /><input aria-label="Action name" value={action.name} onChange={(e) => setAction({ ...action, name: e.target.value })} /></label>
            <label className="small">Kind<br />
              <select aria-label="Action kind" value={action.action_type} onChange={(e) => setAction({ ...action, action_type: e.target.value })}>
                {TYPES.map((t) => <option key={t}>{t}</option>)}
              </select>
            </label>
            <label className="small">Legal basis<br /><input aria-label="Legal basis" value={action.legal_basis} placeholder="Regulation (EU) 2022/123, Article 9" onChange={(e) => setAction({ ...action, legal_basis: e.target.value })} /></label>
            <label className="small">Request reference<br /><input aria-label="Request reference" value={action.reference} onChange={(e) => setAction({ ...action, reference: e.target.value })} /></label>
            <label className="small">Launched on<br /><input aria-label="Launched on" type="date" value={action.launched_on} onChange={(e) => setAction({ ...action, launched_on: e.target.value })} /></label>
            <label className="small">Forecasts start (YYYY-MM)<br /><input aria-label="Forecast start month" value={action.reporting_start_month} placeholder="2026-12" onChange={(e) => setAction({ ...action, reporting_start_month: e.target.value })} /></label>
            <label className="small">Product groups<br /><input aria-label="Product groups in scope" value={action.groups} placeholder="G01, G05" onChange={(e) => setAction({ ...action, groups: e.target.value })} /></label>
            <label className="small">or ATC codes<br /><input aria-label="ATC codes in scope" value={action.atc} placeholder="J01" onChange={(e) => setAction({ ...action, atc: e.target.value })} /></label>
          </div>
          <button onClick={addAction} disabled={!user || !action.name}>Record action</button>
        </div>
        <div className="panel">
          <h2 style={{ margin: 0 }}>Enter a deadline from the request</h2>
          <p className="small muted" style={{ margin: 0 }}>Only what the request says: the tool never assumes a deadline.</p>
          <div className="grid4">
            <label className="small">Action<br />
              <select aria-label="Deadline action" value={deadline.action_id} onChange={(e) => setDeadline({ ...deadline, action_id: e.target.value })}>
                <option value="">Choose…</option>
                {d?.actions.map((a) => <option key={a.action_id} value={a.action_id}>{a.action_id}</option>)}
              </select>
            </label>
            <label className="small">What is due<br /><input aria-label="What is due" value={deadline.what} onChange={(e) => setDeadline({ ...deadline, what: e.target.value })} /></label>
            <label className="small">Due (Brussels time)<br /><input aria-label="Due date and time" type="datetime-local" value={deadline.due_local} onChange={(e) => setDeadline({ ...deadline, due_local: e.target.value })} /></label>
            <label className="small">Repeat every (days)<br /><input aria-label="Repeat every days" inputMode="numeric" value={deadline.repeat_days} onChange={(e) => setDeadline({ ...deadline, repeat_days: e.target.value })} /></label>
            <label className="small">Where the request says so<br /><input aria-label="Deadline source" value={deadline.source_reference} onChange={(e) => setDeadline({ ...deadline, source_reference: e.target.value })} /></label>
          </div>
          <button onClick={addDeadline} disabled={!user || !deadline.action_id || !deadline.due_local}>Add deadline</button>
        </div>
      </div>
      <div className="panel">
        <h2 style={{ margin: 0 }}>Rehearsal</h2>
        <p className="small" style={{ margin: "4px 0" }}>
          Practise on a copy of this dataset: a fictional public health emergency covering the first three HIGH products, with a request due in 2 days.
        </p>
        <button className="secondary" onClick={rehearse} disabled={!user}>Start a rehearsal on a copy</button>
      </div>
    </>
  );
}
