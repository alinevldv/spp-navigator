"use client";
// Fill in the plan, section by section (PLAN.md step 13). Every save goes through the API, which
// validates the value, logs who changed it, and clears the sign-off of the section it belongs to.
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Field = Schemas["PlanField"];

export default function PlanPage() {
  return (
    <Suspense fallback={<p className="muted">Loading…</p>}>
      <Plan />
    </Suspense>
  );
}

function Plan() {
  const params = useSearchParams();
  const router = useRouter();
  const gid = params.get("group") ?? "G04";
  const { datasetId, asOf, user } = useSettings();
  const plan = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/plan-sections", {
        params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } },
      })),
    [datasetId, asOf, gid],
  );
  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Fill in the plan</h1>
        <GroupPicker value={gid} onChange={(g) => router.push(`/plan?group=${g}`)} inScopeOnly />
        <Link href={`/groups/${gid}`}>Open the product</Link>
        <Link href={`/export?group=${gid}`}>Export</Link>
      </div>
      {!user && <div className="alert warn">Enter your name in the sidebar to save changes.</div>}
      <Loading error={plan.error} loading={plan.loading && !plan.data} />
      {plan.data && <Sections data={plan.data} gid={gid} onSaved={plan.reload} />}
    </>
  );
}

// One section at a time: pick it on the left (with its own meter), fill it in on the right (step 25).
function Sections({ data, gid, onSaved }: { data: Schemas["PlanSections"]; gid: string; onSaved: () => void }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const firstOpen = data.sections.find((s) => s.done < s.required) ?? data.sections[0];
  const current = data.sections.find((s) => s.section === chosen) ?? firstOpen;
  return (
    <>
      <Meter label="Whole plan" done={data.percent} />
      <div className="cols" style={{ gridTemplateColumns: "minmax(220px, 1fr) minmax(0, 3fr)" }}>
        <div className="box">
          {data.sections.map((s) => {
            const pct = s.required ? Math.round((100 * s.done) / s.required) : 100;
            return (
              <button key={s.section} className={`chip ${current.section === s.section ? "on" : ""}`} aria-pressed={current.section === s.section}
                onClick={() => setChosen(s.section)} style={{ textAlign: "left", borderRadius: 10, padding: "8px 12px" }}>
                {s.section}<br /><span className="small">{s.done} of {s.required} done · {pct}%</span>
              </button>
            );
          })}
        </div>
        <section className="panel box" aria-label={current.section}>
          <h2 style={{ margin: 0 }}>{current.section}</h2>
          <div className="small muted">Owner: {current.owner_role || "not set"}</div>
          <div className="fill">
            {current.fields.map((f) => (
              <FieldRow key={`${current.section}-${f.field_id}`} f={f} gid={gid} onSaved={onSaved} />
            ))}
          </div>
        </section>
      </div>
    </>
  );
}

function Meter({ label, done }: { label: string; done: number }) {
  return (
    <div>
      <div className="small">{label}: <b>{done}%</b><Info k="completeness_meter" /></div>
      <div className="bar" style={{ height: 8 }}><span style={{ width: `${done}%`, background: done === 100 ? "var(--low)" : "var(--brand)" }} /></div>
    </div>
  );
}

const STATUS_CLASS: Record<string, string> = { filled: "LOW", justified: "MEDIUM", missing: "HIGH", "not required": "OUT" };

function FieldRow({ f, gid, onSaved }: { f: Field; gid: string; onSaved: () => void }) {
  const [open, setOpen] = useState(f.status === "missing");
  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "8px 0" }}>
      <div className="row" style={{ alignItems: "center", cursor: "pointer" }} onClick={() => setOpen((o) => !o)}>
        <span className={`badge ${STATUS_CLASS[f.status]}`}>{f.status}</span>
        <Info k="field_status" />
        <b>{f.field_id}</b> {f.label}
        {f.note && <span className="small muted">· {f.note}</span>}
      </div>
      {open && (
        <div style={{ margin: "8px 0 4px 12px" }}>
          {f.edits.map((e) => <EditInput key={`${e.table}-${e.row_key}-${e.column}`} e={e} onSaved={onSaved} />)}
          {f.edits.length === 0 && f.status !== "not required" && (
            <div className="small muted">Edited on another page: {f.note || "see the data tables"}.</div>
          )}
          {f.status === "missing" && <JustifyForm gid={gid} fieldId={f.field_id} onSaved={onSaved} />}
        </div>
      )}
    </div>
  );
}

function EditInput({ e, onSaved }: { e: Schemas["PlanEdit"]; onSaved: () => void }) {
  const { datasetId, user } = useSettings();
  const [value, setValue] = useState(e.value);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  async function save() {
    const r = await api.PATCH("/datasets/{dataset_id}/records", {
      params: { path: { dataset_id: datasetId } },
      body: { table: e.table, row_key: e.row_key, field: e.column, value, user },
    });
    if (r.error || !r.data) {
      const detail = (r.error as { detail?: unknown })?.detail;
      setMsg({ ok: false, text: typeof detail === "string" ? detail : "Not saved." });
    } else {
      const cleared = r.data.cleared_signoffs.map((c) => `${c.section} sign-off cleared`).join("; ");
      setMsg({ ok: true, text: `Saved.${cleared ? ` ${cleared}.` : ""}` });
      onSaved();
    }
  }
  return (
    <div className="row" style={{ marginBottom: 6 }}>
      <label style={{ flex: 1, minWidth: 260 }}>
        <span className="small muted">{e.label}</span>
        <br />
        <input value={value} onChange={(ev) => setValue(ev.target.value)} style={{ width: "100%" }} />
      </label>
      <button onClick={save} disabled={!user || value === e.value}>Save</button>
      {msg && <span className={`small ${msg.ok ? "" : "muted"}`} style={{ color: msg.ok ? "var(--low)" : "var(--danger)" }}>{msg.text}</span>}
    </div>
  );
}

function JustifyForm({ gid, fieldId, onSaved }: { gid: string; fieldId: string; onSaved: () => void }) {
  const { datasetId, asOf, user } = useSettings();
  const [show, setShow] = useState(false);
  const [justification, setJustification] = useState("");
  const [risk, setRisk] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  async function save() {
    const r = await api.POST("/datasets/{dataset_id}/groups/{gid}/data-gaps", {
      params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } },
      body: { field_id: fieldId, justification, qualitative_risk: risk, user },
    });
    if (r.error) {
      const detail = (r.error as { detail?: { problems?: string[] } }).detail;
      setProblems(detail?.problems ?? ["Not saved."]);
    } else {
      setProblems([]);
      onSaved();
    }
  }
  if (!show)
    return (
      <button className="secondary" onClick={() => setShow(true)} style={{ marginTop: 6 }}>
        Cannot provide it? Justify instead
      </button>
    );
  return (
    <div className="panel" style={{ marginTop: 8 }}>
      <b>Justify missing data for {fieldId}</b><Info k="data_gaps" />
      <label style={{ display: "block", marginTop: 6 }}>Why the information is not available
        <textarea value={justification} onChange={(e) => setJustification(e.target.value)} rows={2} style={{ width: "100%" }} />
      </label>
      <label style={{ display: "block", marginTop: 6 }}>Qualitative assessment of the risk and possible supply impact
        <textarea value={risk} onChange={(e) => setRisk(e.target.value)} rows={2} style={{ width: "100%" }} />
      </label>
      <div className="row" style={{ marginTop: 6 }}>
        <button onClick={save} disabled={!user}>Save justification</button>
        <button className="secondary" onClick={() => setShow(false)}>Cancel</button>
      </div>
      {problems.length > 0 && <ul className="small">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
    </div>
  );
}
