"use client";
// My tasks (PLAN.md step 31): what needs someone's action, most urgent first. The API gathers it
// from the other screens; this page only lists and filters it.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const PRIORITIES = ["urgent", "soon", "to do"] as const;

export default function TasksPage() {
  const { datasetId, asOf, role, set } = useSettings();
  const [kind, setKind] = useState("");
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/tasks", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf, role } } })),
    [datasetId, asOf, role],
  );
  const kinds = [...new Set((data?.tasks ?? []).map((t) => t.kind))];
  const shown = (data?.tasks ?? []).filter((t) => !kind || t.kind === kind);
  const count = (p: string) => (data?.tasks ?? []).filter((t) => t.priority === p).length;

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>My tasks<Info k="tasks" /></h1>
        <label className="small">Role{" "}
          <select value={role} onChange={(e) => set({ role: e.target.value })}>
            <option value="">All roles</option>
            {(data?.roles ?? []).map((r) => <option key={r}>{r}</option>)}
          </select>
        </label>
        <label className="small">Kind{" "}
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">All kinds</option>
            {kinds.map((k) => <option key={k}>{k}</option>)}
          </select>
        </label>
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && (
        <>
          <div className="tiles">
            <Tile label="Urgent" value={count("urgent")} />
            <Tile label="Soon" value={count("soon")} />
            <Tile label="To do" value={count("to do")} />
          </div>
          {data.tasks.length === 0 ? (
            <div className="alert ok">Nothing to do{role ? ` for ${role}` : ""}. 🎉</div>
          ) : (
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Tasks">
              <table className="compact">
                <thead>
                  <tr><th>Priority</th><th>Kind</th><th>Task</th><th>Details</th><th>Role</th><th><span className="sr-only">Open</span></th></tr>
                </thead>
                <tbody>
                  {shown.map((t, i) => (
                    <tr key={`${t.kind}-${t.group_id}-${t.title}-${i}`}>
                      <td><span className={`badge prio-${PRIORITIES.indexOf(t.priority)}`}>{t.priority}</span></td>
                      <td>{t.kind}</td>
                      <td>{t.title}</td>
                      <td className="muted">{t.detail}</td>
                      <td>{t.owner_role || "anyone"}</td>
                      <td><Link href={t.link}>Open<span className="sr-only">: {t.title}</span> →</Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}
