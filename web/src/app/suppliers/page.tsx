"use client";
// Supplier confirmations (PLAN.md step 40): who must confirm their supply data and when, the
// answers waiting for review, and every e-mail written. The API decides what is due; this page shows it.
import { useState } from "react";
import { DownloadLink } from "@/components/DownloadLink";
import { Info } from "@/components/Info";
import { Loading, Tabs, Tile } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { fileToBase64 } from "@/lib/files";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Tab = "Suppliers" | "Answers to review" | "Documents" | "Outbox";
type Msg = { ok: boolean; text: string } | null;

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

const STATUS_CLASS: Record<string, string> = {
  overdue: "prio-0", "never confirmed": "prio-1", due: "prio-1", "waiting for answer": "prio-2", confirmed: "LOW", "no contact": "prio-0",
};

export default function SuppliersPage() {
  const { datasetId, user } = useSettings();
  const [tab, setTab] = useState<Tab>("Suppliers");
  const [msg, setMsg] = useState<Msg>(null);
  const overview = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/suppliers", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const o = overview.data;
  const count = (s: string) => o?.sites.filter((x) => x.status === s).length ?? 0;

  async function toggle(enabled: boolean) {
    const r = await api.POST("/datasets/{dataset_id}/suppliers/programme", { params: { path: { dataset_id: datasetId } }, body: { enabled, user } });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: enabled ? "Automatic requests and reminders are on." : "Automatic requests and reminders are off." });
    overview.reload();
  }
  async function runNow() {
    const r = await api.POST("/datasets/{dataset_id}/suppliers/run", { params: { path: { dataset_id: datasetId } }, body: { user } });
    if (r.error || !r.data) return setMsg({ ok: false, text: problem(r.error) });
    setMsg({ ok: true, text: `Sent ${r.data.new} request(s) and ${r.data.reminder} reminder(s); ${r.data.expire} old link(s) closed. See the Outbox.` });
    overview.reload();
  }

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Supplier confirmations<Info k="suppliers" /></h1>
        {o && (
          <label className="small">
            <input type="checkbox" checked={o.enabled} disabled={!user} onChange={(e) => toggle(e.target.checked)} /> Send requests and reminders automatically
          </label>
        )}
        <button className="secondary" onClick={runNow} disabled={!user}>Send what is due now</button>
      </div>
      {o && !o.sending_enabled && (
        <p className="small muted" style={{ margin: 0 }}>
          E-mails are kept in the Outbox and not sent, because no mail server is set up (demo). Every {o.settings.interval_days} days per
          supplier · {o.settings.response_days} days to answer · reminder every {o.settings.reminder_every_days} days, at most {o.settings.max_reminders}.
        </p>
      )}
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <Loading error={overview.error} loading={!o} />
      {o && (
        <>
          <div className="tiles">
            <Tile label="Confirmed" value={count("confirmed")} />
            <Tile label="Waiting for answer" value={count("waiting for answer")} />
            <Tile label="Due or never confirmed" value={count("due") + count("never confirmed")} />
            <Tile label="Overdue" value={count("overdue")} />
            <Tile label="Answers to review" value={o.open_proposals} />
          </div>
          <Tabs tabs={["Suppliers", `Answers to review`, "Documents", "Outbox"] as Tab[]} value={tab} onChange={setTab} />
          {tab === "Suppliers" && <SupplierTable sites={o.sites} onSent={(t) => (setMsg({ ok: true, text: t }), overview.reload())} onError={(t) => setMsg({ ok: false, text: t })} />}
          {tab === "Answers to review" && <Proposals onChange={overview.reload} />}
          {tab === "Documents" && <Documents />}
          {tab === "Outbox" && <Outbox />}
        </>
      )}
    </>
  );
}

function SupplierTable({ sites, onSent, onError }: { sites: Schemas["SupplierSiteOut"][]; onSent: (t: string) => void; onError: (t: string) => void }) {
  const { datasetId, user } = useSettings();
  async function ask(siteId: string) {
    const r = await api.POST("/datasets/{dataset_id}/suppliers/{site_id}/send", { params: { path: { dataset_id: datasetId, site_id: siteId } }, body: { user } });
    if (r.error || !r.data) return onError(problem(r.error));
    onSent(`Request sent to ${siteId}, due ${r.data.due_on}. It is in the Outbox; the supplier's page opens from "Open supplier page".`);
  }
  return (
    <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Suppliers">
      <table className="compact">
        <thead>
          <tr><th>Site</th><th>Name</th><th>Country</th><th>Contact</th><th>Status</th><th>Last confirmed</th><th>Next due</th><th>Open request</th><th><span className="sr-only">Actions</span></th></tr>
        </thead>
        <tbody>
          {sites.map((s) => (
            <tr key={s.site_id}>
              <td><b>{s.site_id}</b></td>
              <td>{s.name}</td>
              <td>{s.country}</td>
              <td>{s.contact_name}<br /><span className="small muted">{s.contact_email}</span></td>
              <td><span className={`badge ${STATUS_CLASS[s.status] ?? ""}`}>{s.status}</span></td>
              <td>{s.last_confirmed ?? "—"}</td>
              <td>{s.next_due ?? "—"}</td>
              <td>
                {s.open_request ? (
                  <>
                    due {s.open_request.due_on} · {s.open_request.reminders_sent} reminder(s)<br />
                    <a href={s.open_request.link} target="_blank" rel="noreferrer" className="small">Open supplier page<span className="sr-only"> for {s.site_id}</span> ↗</a>
                  </>
                ) : "—"}
              </td>
              <td><button className="secondary" disabled={!user || !s.contact_email} onClick={() => ask(s.site_id)} aria-label={`Ask ${s.site_id} now`}>Ask now</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Proposals({ onChange }: { onChange: () => void }) {
  const { datasetId, user } = useSettings();
  const list = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/supplier-proposals", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const [msg, setMsg] = useState<Msg>(null);
  async function decide(ids: number[], accept: boolean) {
    const problems: string[] = [];
    for (const id of ids) {
      const r = await api.POST("/datasets/{dataset_id}/supplier-proposals/{proposal_id}", {
        params: { path: { dataset_id: datasetId, proposal_id: id } },
        body: { accept, user },
      });
      if (r.error) problems.push(problem(r.error));
    }
    setMsg(problems.length ? { ok: false, text: problems.join(" ") } : { ok: true, text: `${ids.length} change(s) ${accept ? "accepted: the data is updated and scores recalculated" : "rejected"}.` });
    list.reload();
    onChange();
  }
  if (!list.data) return <Loading error={list.error} loading={list.loading} />;
  const open = list.data.filter((p) => p.status === "open");
  const answers = [...new Set(open.map((p) => p.request_id))];
  return (
    <>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Answers to review">
        <table className="compact">
          <thead><tr><th>Supplier</th><th>Answered by</th><th>Proposed change</th><th>Status</th><th><span className="sr-only">Decide</span></th></tr></thead>
          <tbody>
            {list.data.length === 0 && <tr><td colSpan={5} className="muted">No answers yet.</td></tr>}
            {answers.map((rid) => {
              const items = open.filter((p) => p.request_id === rid);
              return (
                <tr key={`all-${rid}`} className="selected">
                  <td><b>{items[0].site_id}</b></td>
                  <td>{items[0].answered_by}, {items[0].answered_at?.slice(0, 10)}</td>
                  <td>{items.length} change(s) waiting</td>
                  <td />
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button disabled={!user} onClick={() => decide(items.map((p) => p.id), true)}>Accept all from {items[0].site_id}</button>
                  </td>
                </tr>
              );
            })}
            {list.data.map((p) => (
              <tr key={p.id}>
                <td>{p.site_id}</td>
                <td className="small muted">{p.answered_by}</td>
                <td>{p.label}{p.problem && <div className="small" style={{ color: "var(--high)" }}>Could not apply: {p.problem}</div>}</td>
                <td>{p.status}{p.decided_by && <span className="small muted"> by {p.decided_by}</span>}</td>
                <td style={{ whiteSpace: "nowrap" }}>
                  {p.status === "open" && (
                    <>
                      <button className="secondary" disabled={!user} onClick={() => decide([p.id], true)} aria-label={`Accept: ${p.label}`}>Accept</button>{" "}
                      <button className="secondary" disabled={!user} onClick={() => decide([p.id], false)} aria-label={`Reject: ${p.label}`}>Reject</button>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Outbox() {
  const { datasetId } = useSettings();
  const mails = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/outbox", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const [open, setOpen] = useState<number | null>(null);
  if (!mails.data) return <Loading error={mails.error} loading={mails.loading} />;
  const shown = mails.data.find((m) => m.id === open) ?? mails.data[0];
  return (
    <div className="cols wide-left">
      <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Outbox">
        <table className="compact">
          <thead><tr><th>When</th><th>To</th><th>Subject</th><th>Delivery</th></tr></thead>
          <tbody>
            {mails.data.length === 0 && <tr><td colSpan={4} className="muted">No e-mails yet.</td></tr>}
            {mails.data.map((m) => (
              <tr key={m.id} className={`click ${shown?.id === m.id ? "selected" : ""}`} onClick={() => setOpen(m.id)}>
                <td>{m.created_at.replace("T", " ").slice(0, 16)}</td>
                <td>{m.to_name}<br /><span className="small muted">{m.to_address}</span></td>
                <td><button className="linklike" onClick={() => setOpen(m.id)}>{m.subject}</button></td>
                <td className="small">{m.delivery}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="box panel">
        {shown ? (
          <>
            <h2 style={{ margin: 0 }}>{shown.subject}</h2>
            <div className="small muted">To {shown.to_name} &lt;{shown.to_address}&gt;</div>
            <pre className="fill mail-body" tabIndex={0} aria-label="E-mail text">{shown.body}</pre>
          </>
        ) : <p className="muted">Choose an e-mail.</p>}
      </div>
    </div>
  );
}

const DOC_CLASS: Record<string, string> = { valid: "LOW", expiring: "prio-1", expired: "prio-0", missing: "prio-0" };

function Documents() {
  const { datasetId, user } = useSettings();
  const docs = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/supplier-documents", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const [form, setForm] = useState({ site_id: "", doc_type: "GMP certificate", reference: "", issued_on: "", valid_until: "" });
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState<Msg>(null);
  if (!docs.data) return <Loading error={docs.error} loading={docs.loading} />;
  const d = docs.data;
  const site = form.site_id || d.sites[0]?.site_id || "";
  async function upload() {
    const r = await api.POST("/datasets/{dataset_id}/supplier-documents", {
      params: { path: { dataset_id: datasetId } },
      body: { ...form, site_id: site, user, issued_by: "", file_name: file?.name ?? "", file_base64: file ? await fileToBase64(file) : "" },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Added ${form.doc_type} ${form.reference} for ${site}.` });
    docs.reload();
  }
  return (
    <div className="cols wide-left">
      <div className="box panel">
        <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Required documents">
          <table className="compact">
            <thead><tr><th>Site</th><th>Required documents<Info k="supplier_documents" /></th></tr></thead>
            <tbody>
              {d.sites.map((s) => (
                <tr key={s.site_id}>
                  <td><b>{s.site_id}</b> {s.name}<br /><span className="small muted">{s.relationship}</span></td>
                  <td>
                    {s.requirements.map((r) => {
                      const held = d.documents.find((x) => x.site_id === s.site_id && x.doc_type === r.doc_type && x.reference === r.reference);
                      return (
                        <div key={r.doc_type} className="small">
                          <span className={`badge ${DOC_CLASS[r.status]}`}>{r.status}</span> {r.doc_type}
                          {r.reference && <> · {r.reference}</>}{r.valid_until && <> · until {r.valid_until}</>}
                          {held?.has_file && <> · <DownloadLink path={`/datasets/${datasetId}/supplier-documents/file?row_key=${encodeURIComponent(held.row_key)}`}>file</DownloadLink></>}
                        </div>
                      );
                    })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="box panel">
        <h2 style={{ margin: 0 }}>Add a document</h2>
        {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
        <div className="grid4">
          <label className="small">Site<br />
            <select value={site} onChange={(e) => setForm({ ...form, site_id: e.target.value })}>
              {d.sites.map((s) => <option key={s.site_id} value={s.site_id}>{s.site_id} {s.name}</option>)}
            </select>
          </label>
          <label className="small">Kind<br />
            <select value={form.doc_type} onChange={(e) => setForm({ ...form, doc_type: e.target.value })}>
              {["GMP certificate", "GDP certificate", "quality agreement", "business continuity plan", "audit report", "other"].map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <label className="small">Reference<br /><input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></label>
          <label className="small">Issued<br /><input type="date" value={form.issued_on} onChange={(e) => setForm({ ...form, issued_on: e.target.value })} /></label>
          <label className="small">Valid until<br /><input type="date" value={form.valid_until} onChange={(e) => setForm({ ...form, valid_until: e.target.value })} /></label>
          <label className="small">File (optional)<br /><input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
        </div>
        <button onClick={upload} disabled={!user || !form.reference.trim()}>Add document</button>
        <p className="small muted" style={{ margin: 0 }}>Suppliers can also send documents through their confirmation link; you then accept them under Answers to review.</p>
      </div>
    </div>
  );
}
