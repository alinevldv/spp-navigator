"use client";
// People and roles (PLAN.md step 52): who may sign in and what each may change. Only the
// Administrator changes roles; the API checks that and logs every change.
import { useState } from "react";
import { useSession } from "@/components/AppShell";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

export default function PeoplePage() {
  const { datasetId, user } = useSettings();
  const session = useSession();
  const people = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/people", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const roles = useApi(async () => unwrap(await api.GET("/roles")), []);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [form, setForm] = useState({ name: "", email: "", roles: [] as string[] });
  const isAdmin = session.roles.includes("Administrator");

  async function toggle(p: { id: number; name: string; email: string; roles: string[] }, role: string) {
    const next = p.roles.includes(role) ? p.roles.filter((r) => r !== role) : [...p.roles, role];
    const r = await api.PATCH("/datasets/{dataset_id}/people/{person_id}", {
      params: { path: { dataset_id: datasetId, person_id: p.id } },
      body: { name: p.name, email: p.email, roles: next, user },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Roles of ${p.name} changed (logged).` });
    people.reload();
  }
  async function add() {
    const r = await api.POST("/datasets/{dataset_id}/people", { params: { path: { dataset_id: datasetId } }, body: { ...form, user } });
    if (r.error) return setMsg({ ok: false, text: problem(r.error) });
    setMsg({ ok: true, text: `${form.name} added.` });
    setForm({ name: "", email: "", roles: [] });
    people.reload();
  }

  return (
    <>
      <h1>People and roles<Info k="people_roles" /></h1>
      <p className="muted small">
        Fictional people for this demo. {isAdmin ? "You are the Administrator: you can change roles here." : "Only the Administrator changes roles."}
      </p>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <div className="panel" style={{ overflowX: "auto" }}>
        <Loading error={people.error ?? roles.error} loading={!people.data || !roles.data} />
        {people.data && roles.data && (
          <table aria-label="People and their roles">
            <thead>
              <tr>
                <th scope="col">Person</th>
                {roles.data.map((r) => <th key={r.role} scope="col" className="small" title={r.text}>{r.role}</th>)}
              </tr>
            </thead>
            <tbody>
              {people.data.map((p) => (
                <tr key={p.id}>
                  <th scope="row">{p.name}<div className="small" style={{ fontWeight: 400 }}>{p.email}</div></th>
                  {roles.data!.map((r) => (
                    <td key={r.role} style={{ textAlign: "center" }}>
                      <input
                        type="checkbox"
                        checked={p.roles.includes(r.role)}
                        disabled={!isAdmin}
                        onChange={() => toggle(p, r.role)}
                        aria-label={`${p.name}: ${r.role}`}
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {isAdmin && (
        <div className="panel">
          <h2 style={{ margin: 0 }}>Add a person</h2>
          <div className="row" style={{ alignItems: "end" }}>
            <label className="small">Name<br /><input aria-label="New person's name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
            <label className="small">E-mail<br /><input aria-label="New person's e-mail" value={form.email} placeholder="name@company.example" onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
            <label className="small">Role<br />
              <select aria-label="New person's role" value={form.roles[0] ?? ""} onChange={(e) => setForm({ ...form, roles: e.target.value ? [e.target.value] : [] })}>
                <option value="">Choose…</option>
                {roles.data?.map((r) => <option key={r.role} value={r.role}>{r.role}</option>)}
              </select>
            </label>
            <button onClick={add} disabled={!form.name || form.roles.length === 0}>Add</button>
          </div>
        </div>
      )}
      <div className="panel">
        <h2 style={{ margin: 0 }}>What each role may do</h2>
        <ul className="small">
          {roles.data?.map((r) => <li key={r.role}><b>{r.role}</b>: {r.text}</li>)}
        </ul>
      </div>
    </>
  );
}
