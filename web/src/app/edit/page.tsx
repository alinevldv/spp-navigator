"use client";
// Edit data, sign off sections, change history. Every change is logged; editing data clears the
// sign-offs of the sections that use it (PLAN.md step 7).
import { Info } from "@/components/Info";
import { useState } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { DataTable, Loading, Tabs } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Tab = "Sign-off" | "Edit a value" | "Change history";

export default function EditPage() {
  const { user } = useSettings();
  const [gid, setGid] = useState("G01");
  const [tab, setTab] = useState<Tab>("Sign-off");
  return (
    <>
      <h1>Edit data and sign off</h1>
      {!user && <div className="alert warn">Enter your name in the sidebar to edit or sign off.</div>}
      <GroupPicker value={gid} onChange={setGid} />
      <Tabs tabs={["Sign-off", "Edit a value", "Change history"] as Tab[]} value={tab} onChange={setTab} />
      {tab === "Sign-off" && <SignOff gid={gid} />}
      {tab === "Edit a value" && <EditValue gid={gid} />}
      {tab === "Change history" && <History />}
    </>
  );
}

function SignOff({ gid }: { gid: string }) {
  const { datasetId, user } = useSettings();
  const status = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/signoffs", { params: { path: { dataset_id: datasetId, gid } } })),
    [datasetId, gid],
  );
  const [section, setSection] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const chosen = section || status.data?.[0]?.section || "";
  async function sign() {
    const r = await api.POST("/datasets/{dataset_id}/signoffs", { params: { path: { dataset_id: datasetId } }, body: { group_id: gid, section: chosen, user } });
    setMsg(r.error ? "Sign-off failed." : `Signed: ${gid} ${chosen}.`);
    status.reload();
  }
  if (!status.data) return <Loading error={status.error} loading={status.loading} />;
  return (
    <>
      <p className="small muted">What a sign-off means<Info k="signoff" /></p>
      <DataTable rows={status.data.map((s) => ({ Section: s.section, "Owner role": s.owner_role, Signed: s.signed ? "✅" : "—", By: s.user, On: s.signed_at ?? "" }))} />
      <div className="row" style={{ marginTop: 12 }}>
        <select aria-label="Section to sign" value={chosen} onChange={(e) => setSection(e.target.value)}>
          {status.data.map((s) => <option key={s.section}>{s.section}</option>)}
        </select>
        <button onClick={sign} disabled={!user}>Sign off</button>
      </div>
      {msg && <div className="alert ok">{msg}</div>}
    </>
  );
}

function EditValue({ gid }: { gid: string }) {
  const { datasetId, user } = useSettings();
  const tables = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/tables", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const [table, setTable] = useState("management_measures");
  const rows = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/tables/{table}", { params: { path: { dataset_id: datasetId, table }, query: { group_id: gid } } })),
    [datasetId, table, gid],
  );
  const [rowKey, setRowKey] = useState("");
  const [field, setField] = useState("");
  const [value, setValue] = useState<string | null>(null);
  const [result, setResult] = useState<{ ok: boolean; text: string; cleared: string[] } | null>(null);
  const row = rows.data?.find((r) => r.row_key === rowKey) ?? rows.data?.[0];
  const fields = row ? Object.keys(row).filter((f) => f !== "row_key") : [];
  const chosenField = fields.includes(field) ? field : fields[0] ?? "";
  const current = row ? String(row[chosenField] ?? "") : "";
  const shown = value ?? current;

  async function save() {
    if (!row) return;
    const r = await api.PATCH("/datasets/{dataset_id}/records", {
      params: { path: { dataset_id: datasetId } },
      body: { table, row_key: String(row.row_key), field: chosenField, value: shown, user },
    });
    if (r.error || !r.data) {
      const detail = (r.error as { detail?: unknown })?.detail;
      setResult({ ok: false, text: typeof detail === "string" ? detail : "Save failed.", cleared: [] });
    } else {
      setResult({
        ok: true,
        text: `Saved: '${r.data.old_value}' → '${r.data.new_value}'. Scores are recalculated.`,
        cleared: r.data.cleared_signoffs.map((c) => `${c.product_group_id} ${c.section} (was signed by ${c.user})`),
      });
      setValue(null);
      rows.reload();
    }
  }

  return (
    <>
      <div className="row">
        <label>Table<br />
          <select value={table} onChange={(e) => (setTable(e.target.value), setRowKey(""), setField(""), setValue(null))}>
            {(tables.data ?? [table]).map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label>Row<br />
          <select value={row ? String(row.row_key) : ""} onChange={(e) => (setRowKey(e.target.value), setValue(null))} style={{ minWidth: 260 }}>
            {(rows.data ?? []).map((r) => <option key={String(r.row_key)}>{String(r.row_key)}</option>)}
          </select>
        </label>
        <label>Field<br />
          <select value={chosenField} onChange={(e) => (setField(e.target.value), setValue(null))}>
            {fields.map((f) => <option key={f}>{f}</option>)}
          </select>
        </label>
      </div>
      {rows.data && rows.data.length === 0 && <p className="muted">No rows for this group in this table.</p>}
      {row && (
        <div className="row" style={{ marginTop: 12 }}>
          <label style={{ flex: 1 }}>New value<br />
            <input value={shown} onChange={(e) => setValue(e.target.value)} style={{ width: "100%" }} />
          </label>
          <button onClick={save} disabled={!user || shown === current}>Save</button>
        </div>
      )}
      <p className="small muted">Numbers as 12 or 12.5, dates as YYYY-MM-DD, yes/no as Y or N.</p>
      {result && (
        <div className={`alert ${result.ok ? "ok" : "error"}`}>
          {result.text}
          {result.cleared.length > 0 && <ul>{result.cleared.map((c) => <li key={c}>Sign-off cleared: {c}</li>)}</ul>}
        </div>
      )}
    </>
  );
}

function History() {
  const { datasetId } = useSettings();
  const h = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/changes", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  if (!h.data) return <Loading error={h.error} loading={h.loading} />;
  return <DataTable rows={h.data.map((c) => ({ When: c.when.replace("T", " ").slice(0, 19), User: c.user, Action: c.action, Table: c.table, Row: c.row, Field: c.field, Old: c.old, New: c.new, Detail: c.detail }))} />;
}
