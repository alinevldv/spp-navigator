"use client";
// Authority requests (step 22): log a request, watch the two-day deadline, work the checklist, submit.
import Link from "next/link";
import { useState } from "react";
import { DownloadLink } from "@/components/DownloadLink";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Req = Schemas["RequestOut"];
const STATUS_BADGE: Record<string, string> = { open: "MEDIUM", overdue: "HIGH", submitted: "LOW", "submitted late": "HIGH" };

export default function RequestsPage() {
  const { datasetId, asOf } = useSettings();
  const list = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/requests", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  return (
    <>
      <h1>Authority requests<Info k="requests" /></h1>
      <NewRequestForm onCreated={list.reload} />
      <Loading error={list.error} loading={list.loading && !list.data} />
      {list.data?.length === 0 && <p className="muted">No request logged yet.</p>}
      {list.data?.map((r) => <RequestCard key={r.id} r={r} onChanged={list.reload} />)}
    </>
  );
}

function NewRequestForm({ onCreated }: { onCreated: () => void }) {
  const { datasetId, asOf, user } = useSettings();
  const [authority, setAuthority] = useState("");
  const [country, setCountry] = useState("");
  const [groups, setGroups] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  async function create() {
    const r = await api.POST("/datasets/{dataset_id}/requests", {
      params: { path: { dataset_id: datasetId }, query: { as_of: asOf } },
      body: { authority, country, group_ids: groups.split(/[ ,;]+/).filter(Boolean).map((g) => g.toUpperCase()), user },
    });
    if (r.error) setMsg(String((r.error as { detail?: unknown }).detail ?? "Not logged."));
    else {
      setMsg(null);
      setAuthority("");
      setCountry("");
      setGroups("");
      onCreated();
    }
  }
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <b>Log a new request</b>
      <div className="row" style={{ marginTop: 8 }}>
        <label>Authority<br /><input value={authority} onChange={(e) => setAuthority(e.target.value)} placeholder="e.g. BfArM" /></label>
        <label>Country<br /><input value={country} onChange={(e) => setCountry(e.target.value)} placeholder="DE" style={{ width: 70 }} /></label>
        <label style={{ flex: 1, minWidth: 180 }}>Product groups<br /><input value={groups} onChange={(e) => setGroups(e.target.value)} placeholder="G04, G13" style={{ width: "100%" }} /></label>
        <button onClick={create} disabled={!user || !authority || !groups}>Log request</button>
      </div>
      {!user && <div className="small muted">Enter your name in the sidebar to log a request.</div>}
      {msg && <div className="alert error">{msg}</div>}
    </div>
  );
}

function RequestCard({ r, onChanged }: { r: Req; onChanged: () => void }) {
  const { datasetId, asOf, user } = useSettings();
  const [msg, setMsg] = useState<string | null>(null);
  async function submit() {
    const res = await api.POST("/datasets/{dataset_id}/requests/{rid}/submit", {
      params: { path: { dataset_id: datasetId, rid: r.id }, query: { as_of: asOf } },
      body: { user },
    });
    if (res.error) setMsg("Not submitted: fix the blockers first.");
    else onChanged();
  }
  const left = r.hours_left;
  const time = r.submitted_at ? `sent ${r.submitted_at.replace("T", " ").slice(0, 16)}` : left < 0 ? `${Math.abs(left).toFixed(0)} h overdue` : `${left.toFixed(0)} h left`;
  return (
    <div className="panel" style={{ marginBottom: 12 }}>
      <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <b>Request {r.id}</b> from {r.authority} ({r.country}) for {r.group_ids.map((g, i) => <span key={g}>{i > 0 && ", "}<Link href={`/groups/${g}`}>{g}</Link></span>)}
          <div className="small muted">Received {r.received_at.replace("T", " ").slice(0, 16)} · due {r.deadline.replace("T", " ").slice(0, 16)} (two days)</div>
        </div>
        <div style={{ textAlign: "right" }}>
          <span className={`badge ${STATUS_BADGE[r.status]}`}>{r.status}</span>
          <div className="small"><b>{time}</b></div>
        </div>
      </div>
      {!r.submitted_at && (
        <>
          <h3>Checklist<Info k="checklist" /> <span className="small muted">({r.blockers} blocker(s), {r.todos} to-do(s))</span></h3>
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {r.checklist.map((i, k) => (
              <li key={k} style={{ color: i.blocking ? "var(--danger)" : undefined }}>
                <b>{i.group_id}</b> · {i.text} <span className="small muted">({i.owner_role || "owner not set"}{i.blocking ? ", blocks export" : ""})</span>
              </li>
            ))}
          </ul>
          <div className="row" style={{ marginTop: 10 }}>
            <button onClick={submit} disabled={!user || r.blockers > 0}>Export and record as sent</button>
            {r.blockers > 0 && <Link href={`/plan?group=${r.checklist.find((i) => i.blocking)?.group_id ?? r.group_ids[0]}`}>Fix in the plan form</Link>}
          </div>
          {msg && <div className="alert error">{msg}</div>}
        </>
      )}
      {r.plan_version_id && (
        <p className="small">
          Answered with plan v{r.plan_version_id}: <DownloadLink path={`/plan-versions/${r.plan_version_id}/file?format=pdf`}>PDF</DownloadLink> ·{" "}
          <DownloadLink path={`/plan-versions/${r.plan_version_id}/file?format=docx`}>Word</DownloadLink>
        </p>
      )}
    </div>
  );
}
