"use client";
// Build a company's data in the app (PLAN.md step 28): start an empty dataset, then fill its tables
// in order with forms. Every row is validated and logged by the API; nothing is calculated here.
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Info } from "@/components/Info";
import { Loading, Tabs } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type TableSpec = Schemas["TableSpec"];
type ColumnSpec = Schemas["ColumnSpec"];
type Row = Record<string, unknown>;
type AddMode = "Add a row" | "Add many rows";
type BulkRow = Schemas["BulkRow"];

/** The API's error text, whatever shape it came in. */
function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

export default function CompanyDataPage() {
  const { datasetId } = useSettings();
  const specs = useApi(async () => unwrap(await api.GET("/table-specs")), []);
  const counts = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/table-counts", { params: { path: { dataset_id: datasetId } } })),
    [datasetId],
  );
  const [table, setTable] = useState("product_groups");
  useEffect(() => {
    // Links from the checklist (step 36) open a given table: /company-data?table=market_volumes
    const preset = new URLSearchParams(window.location.search).get("table");
    if (preset) setTable(preset);
  }, []);
  const spec = specs.data?.find((s) => s.table === table);

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Company data<Info k="company_data" /></h1>
        <NewDataset />
      </div>
      <Loading error={specs.error ?? counts.error} loading={!specs.data} />
      {specs.data && (
        <div className="cols" style={{ gridTemplateColumns: "minmax(220px, 1fr) minmax(0, 4fr)" }}>
          <TableList specs={specs.data} counts={counts.data ?? {}} table={table} onSelect={setTable} />
          {spec && <TableEditor key={`${datasetId}-${table}`} spec={spec} specs={specs.data} onChanged={counts.reload} />}
        </div>
      )}
    </>
  );
}

function NewDataset() {
  const { user, set } = useSettings();
  const [name, setName] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  async function create() {
    const r = await api.POST("/datasets", { body: { name, user } });
    if (r.error || !r.data) return setMsg({ ok: false, text: problem(r.error) });
    setMsg({ ok: true, text: `Created "${r.data.name}". It is now the selected dataset: fill it in below.` });
    setName("");
    set({ datasetId: r.data.id });
  }
  return (
    <div className="row" style={{ alignItems: "center", marginLeft: "auto" }}>
      <input aria-label="New dataset name" placeholder="New dataset name" value={name} onChange={(e) => setName(e.target.value)} style={{ width: 200 }} />
      <button onClick={create} disabled={!user || !name.trim()}>Create empty dataset</button>
      {!user && <span className="small muted">Enter your name in the sidebar first.</span>}
      {msg && <span className={`small alert ${msg.ok ? "ok" : "error"}`} style={{ margin: 0, padding: "4px 10px" }} role="status">{msg.text}</span>}
    </div>
  );
}

function TableList({ specs, counts, table, onSelect }: { specs: TableSpec[]; counts: Record<string, number>; table: string; onSelect: (t: string) => void }) {
  const stages = [...new Set(specs.map((s) => s.stage))];
  return (
    <nav className="box panel" aria-label="Tables">
      <div className="fill" tabIndex={0} role="region" aria-label="Tables to fill in">
        {stages.map((stage) => (
          <div key={stage} style={{ marginBottom: 8 }}>
            <div className="small muted" style={{ fontWeight: 600 }}>{stage}</div>
            {specs.filter((s) => s.stage === stage).map((s) => (
              <button
                key={s.table}
                className={`listbtn ${s.table === table ? "on" : ""}`}
                aria-current={s.table === table ? "true" : undefined}
                onClick={() => onSelect(s.table)}
              >
                <span>{s.title}</span>
                <span className="small">{counts[s.table] ? counts[s.table] : "—"}</span>
              </button>
            ))}
          </div>
        ))}
      </div>
    </nav>
  );
}

function TableEditor({ spec, specs, onChanged }: { spec: TableSpec; specs: TableSpec[]; onChanged: () => void }) {
  const { datasetId, user } = useSettings();
  const rows = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/tables/{table}", { params: { path: { dataset_id: datasetId, table: spec.table } } })),
    [datasetId, spec.table],
  );
  const referred = useMemo(() => [...new Set(spec.columns.map((c) => c.refers_to).filter((t): t is string => !!t))], [spec]);
  const options = useApi(async () => {
    const out: Record<string, { value: string; label: string }[]> = {};
    for (const t of referred) {
      const data = unwrap(await api.GET("/datasets/{dataset_id}/tables/{table}", { params: { path: { dataset_id: datasetId, table: t } } }));
      out[t] = data.map((r) => ({ value: String(r.row_key), label: `${r.row_key} ${String(r.name ?? r.trade_name ?? r.inn ?? r.title ?? "")}`.trim() }));
    }
    return out;
  }, [datasetId, referred.join()]);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [mode, setMode] = useState<AddMode>("Add a row");
  const [editing, setEditing] = useState<Row | null>(null);

  async function remove(rowKey: string) {
    const r = await api.DELETE("/datasets/{dataset_id}/tables/{table}/rows", {
      params: { path: { dataset_id: datasetId, table: spec.table }, query: { row_key: rowKey, user } },
    });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: `Deleted ${rowKey}.${cleared(r.data?.cleared_signoffs)}` });
    rows.reload();
    onChanged();
  }

  const shown = spec.columns.slice(0, 7);
  return (
    <div className="box panel">
      <div className="row" style={{ alignItems: "baseline" }}>
        <h2 style={{ margin: 0 }}>{spec.title}</h2>
        <span className="small muted">{spec.purpose}</span>
        {spec.table === "supply_links" && <Link className="small" href="/chain-constructor">Model supply chains in the constructor →</Link>}
      </div>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status" style={{ margin: 0 }}>{msg.text}</div>}
      <Loading error={rows.error} loading={!rows.data} />
      {rows.data && (
        <div className="table-wrap fill" tabIndex={0} role="region" aria-label={`${spec.title} rows`}>
          <table className="compact">
            <thead>
              <tr>
                <th><span className="sr-only">Delete</span></th>
                {shown.map((c) => <th key={c.name}>{c.name}</th>)}
                {spec.columns.length > shown.length && <th>+{spec.columns.length - shown.length} more</th>}
              </tr>
            </thead>
            <tbody>
              {rows.data.length === 0 && (
                <tr><td colSpan={shown.length + 2} className="muted">No rows yet. Add the first one below.</td></tr>
              )}
              {rows.data.map((r) => (
                <tr key={String(r.row_key)} className={editing?.row_key === r.row_key ? "selected" : ""}>
                  <td style={{ whiteSpace: "nowrap" }}>
                    <button className="secondary" onClick={() => setEditing(r)} aria-label={`Edit ${r.row_key}`}>Edit</button>{" "}
                    <button className="secondary" onClick={() => remove(String(r.row_key))} disabled={!user} aria-label={`Delete ${r.row_key}`}>Delete</button>
                  </td>
                  {shown.map((c) => <td key={c.name}>{String(r[c.name] ?? "")}</td>)}
                  {spec.columns.length > shown.length && <td />}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing ? (
        <EditRow
          key={String(editing.row_key)}
          spec={spec}
          specs={specs}
          row={editing}
          options={options.data ?? {}}
          onDone={(text) => (setEditing(null), text && (setMsg({ ok: true, text }), rows.reload(), onChanged()))}
          onError={(text) => setMsg({ ok: false, text })}
        />
      ) : (
        <Tabs tabs={["Add a row", "Add many rows"] as AddMode[]} value={mode} onChange={setMode} />
      )}
      {editing ? null : mode === "Add a row" ? (
        <AddRow
          spec={spec}
          specs={specs}
          options={options.data ?? {}}
          onAdded={(text) => (setMsg({ ok: true, text }), rows.reload(), onChanged())}
          onError={(text) => setMsg({ ok: false, text })}
        />
      ) : (
        <BulkAdd
          spec={spec}
          onAdded={(text) => (setMsg({ ok: true, text }), rows.reload(), onChanged())}
          onError={(text) => setMsg({ ok: false, text })}
        />
      )}
    </div>
  );
}

/** Step 34: change any value of a row in one form; identifying fields cannot change. */
function EditRow({ spec, specs, row, options, onDone, onError }: {
  spec: TableSpec;
  specs: TableSpec[];
  row: Row;
  options: Record<string, { value: string; label: string }[]>;
  onDone: (text: string) => void;
  onError: (text: string) => void;
}) {
  const { datasetId, user } = useSettings();
  const original = Object.fromEntries(spec.columns.map((c) => [c.name, String(row[c.name] ?? "")]));
  const [values, setValues] = useState<Record<string, string>>(original);
  const changed = spec.columns.filter((c) => values[c.name] !== original[c.name]);

  async function save() {
    const r = await api.PATCH("/datasets/{dataset_id}/tables/{table}/rows", {
      params: { path: { dataset_id: datasetId, table: spec.table } },
      body: { row_key: String(row.row_key), values: Object.fromEntries(changed.map((c) => [c.name, values[c.name]])), user },
    });
    if (r.error || !r.data) return onError(problem(r.error));
    const list = r.data.changed.map((c) => `${c.field}: '${c.old}' → '${c.new}'`).join("; ");
    onDone(`Saved ${row.row_key}: ${list}. Scores are recalculated.${cleared(r.data.cleared_signoffs)}`);
  }

  return (
    <form className="addrow" aria-label={`Edit ${row.row_key}`} onSubmit={(e) => { e.preventDefault(); save(); }}>
      <div className="small" style={{ gridColumn: "1 / -1" }}>
        <b>Editing {String(row.row_key)}</b> <span className="muted">· fields marked * identify the row and cannot change; delete and add the row instead.</span>
      </div>
      {spec.columns.map((c) =>
        c.key ? (
          <div key={c.name}>
            <label className="small" htmlFor={`e-${c.name}`}>{c.name} *</label>
            <input id={`e-${c.name}`} value={values[c.name]} readOnly disabled />
          </div>
        ) : (
          <Field key={c.name} idPrefix="e" column={c} value={values[c.name]} options={c.refers_to ? (options[c.refers_to] ?? []) : undefined}
            referredTitle={specs.find((x) => x.table === c.refers_to)?.title}
            onChange={(v) => setValues((vs) => ({ ...vs, [c.name]: v }))} />
        ),
      )}
      <div style={{ gridColumn: "1 / -1" }} className="row">
        <button type="submit" disabled={!user || changed.length === 0}>Save {changed.length || ""} change{changed.length === 1 ? "" : "s"}</button>
        <button type="button" className="secondary" onClick={() => onDone("")}>Cancel</button>
        {!user && <span className="small muted">Enter your name in the sidebar to save.</span>}
      </div>
    </form>
  );
}

/** Step 30: paste rows copied from Excel or upload a CSV file, check them, then add the good ones. */
function BulkAdd({ spec, onAdded, onError }: { spec: TableSpec; onAdded: (text: string) => void; onError: (text: string) => void }) {
  const { datasetId, user } = useSettings();
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<BulkRow[] | null>(null);
  const header = spec.columns.map((c) => c.name).join("\t");
  const good = preview?.filter((r) => !r.problem).length ?? 0;

  async function send(apply: boolean) {
    const r = await api.POST("/datasets/{dataset_id}/tables/{table}/bulk", {
      params: { path: { dataset_id: datasetId, table: spec.table } },
      body: { text, user, apply },
    });
    if (r.error || !r.data) {
      setPreview(null);
      return onError(problem(r.error));
    }
    if (!apply) return setPreview(r.data.rows);
    setPreview(null);
    setText("");
    const skipped = r.data.rows.length - r.data.added;
    onAdded(`Added ${r.data.added} row(s)${skipped ? `; ${skipped} with problems were left out` : ""}. Scores are recalculated.${cleared(r.data.cleared_signoffs)}`);
  }

  async function readFile(file: File | undefined) {
    if (!file) return;
    setText(await file.text());
    setPreview(null);
  }

  return (
    <div className="addrow" style={{ gridTemplateColumns: "minmax(0, 3fr) minmax(0, 2fr)" }}>
      <div className="stack" style={{ gap: 6 }}>
        <label htmlFor="bulk-text" className="small">
          Paste rows copied from Excel, with the column names in the first line, or choose a CSV file.
        </label>
        <textarea id="bulk-text" rows={6} value={text} onChange={(e) => (setText(e.target.value), setPreview(null))}
          placeholder={header} style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }} />
        <div className="row" style={{ alignItems: "center" }}>
          <input type="file" accept=".csv,.txt,.tsv" aria-label="CSV file" onChange={(e) => readFile(e.target.files?.[0])} />
          <button type="button" className="secondary" onClick={() => navigator.clipboard?.writeText(header)}>Copy column names</button>
          <button type="button" className="secondary" onClick={() => send(false)} disabled={!text.trim()}>Check</button>
          <button type="button" onClick={() => send(true)} disabled={!user || !preview || good === 0}>
            Add {good} row{good === 1 ? "" : "s"}
          </button>
        </div>
        {!user && <span className="small muted">Enter your name in the sidebar to add rows.</span>}
      </div>
      <div className="table-wrap" style={{ maxHeight: "30vh", overflow: "auto" }} tabIndex={0} role="region" aria-label="Check result">
        {preview ? (
          <table className="compact">
            <thead><tr><th>Line</th><th>Row</th><th>Result</th></tr></thead>
            <tbody>
              {preview.map((r) => (
                <tr key={r.line}>
                  <td>{r.line}</td>
                  <td>{r.row_key}</td>
                  <td className={r.problem ? "bad" : "good"}>{r.problem || "OK"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="small muted" style={{ margin: 0 }}>Click Check to see each line&apos;s result before anything is added. Lines with a problem are left out.</p>
        )}
      </div>
    </div>
  );
}

function cleared(list?: { product_group_id?: unknown; section?: unknown }[]): string {
  return list && list.length ? ` Sign-off cleared: ${list.map((c) => `${c.product_group_id} ${c.section}`).join(", ")}.` : "";
}

function AddRow({ spec, specs, options, onAdded, onError }: {
  spec: TableSpec;
  specs: TableSpec[];
  options: Record<string, { value: string; label: string }[]>;
  onAdded: (text: string) => void;
  onError: (text: string) => void;
}) {
  const { datasetId, user } = useSettings();
  const [values, setValues] = useState<Record<string, string>>({});
  const missing = spec.columns.filter((c) => c.key && !values[c.name]?.trim());

  async function add() {
    const r = await api.POST("/datasets/{dataset_id}/tables/{table}/rows", {
      params: { path: { dataset_id: datasetId, table: spec.table } },
      body: { values, user },
    });
    if (r.error || !r.data) return onError(problem(r.error));
    setValues({});
    onAdded(`Added ${r.data.row_key}. Scores are recalculated.${cleared(r.data.cleared_signoffs)}`);
  }

  return (
    <form
      className="addrow"
      aria-label={`Add a row to ${spec.title}`}
      onSubmit={(e) => { e.preventDefault(); add(); }}
    >
      <div className="small muted" style={{ gridColumn: "1 / -1" }}>
        Add a row. Fields marked * identify the row and are required; hover a field for what it holds.
      </div>
      {spec.columns.map((c) => (
        <Field key={c.name} column={c} value={values[c.name] ?? ""} options={c.refers_to ? (options[c.refers_to] ?? []) : undefined}
          referredTitle={specs.find((s) => s.table === c.refers_to)?.title}
          onChange={(v) => setValues((vs) => ({ ...vs, [c.name]: v }))} />
      ))}
      <div style={{ gridColumn: "1 / -1" }} className="row">
        <button type="submit" disabled={!user || missing.length > 0}>Add row</button>
        {missing.length > 0 && <span className="small muted">Still needed: {missing.map((c) => c.name).join(", ")}</span>}
      </div>
    </form>
  );
}

/** The example in a help text ("..., e.g. DE; FR") to show inside an empty field. */
function example(help: string): string {
  const m = help.match(/e\.g\. ([^()]+?)(?: \(|$)/);
  return m ? m[1] : "";
}

function Field({ column, value, options, referredTitle, onChange, idPrefix = "f" }: {
  idPrefix?: string;
  column: ColumnSpec;
  value: string;
  options?: { value: string; label: string }[];
  referredTitle?: string;
  onChange: (v: string) => void;
}) {
  const id = `${idPrefix}-${column.name}`;
  const hint = [column.help, column.kind !== "text" ? `(${column.kind}${column.kind === "date" ? ", YYYY-MM-DD" : ""})` : ""].filter(Boolean).join(" ");
  const label = <label htmlFor={id} className="small" title={hint}>{column.name}{column.key ? " *" : ""}</label>;
  if (column.choices.length > 0 || options) {
    const list = options ?? column.choices.map((c) => ({ value: c, label: c }));
    return (
      <div>
        {label}
        <select id={id} value={value} onChange={(e) => onChange(e.target.value)} title={hint}>
          <option value="">{options && list.length === 0 ? `(add ${referredTitle ?? "rows"} first)` : "—"}</option>
          {list.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </div>
    );
  }
  return (
    <div>
      {label}
      <input id={id} value={value} onChange={(e) => onChange(e.target.value)} title={hint}
        placeholder={column.kind === "date" ? "YYYY-MM-DD" : column.name === "month" ? "YYYY-MM" : example(column.help)}
        inputMode={column.kind.includes("number") ? "decimal" : undefined} />
    </div>
  );
}
