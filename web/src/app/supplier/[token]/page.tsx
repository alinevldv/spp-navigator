"use client";
// The supplier's page (PLAN.md step 40): opened from the personal link in the e-mail, no sign-in.
// It shows only this supplier's data. Answers go to the company as proposals; nothing changes until
// someone there accepts them.
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Loading } from "@/components/ui";
import { fileToBase64 } from "@/lib/files";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useApi } from "@/lib/useApi";

type Form = Schemas["SupplierFormOut"];
type Answer = Schemas["AnswerBody"];

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Sending failed. Please try again.";
}

/** The answer that means "everything is as you have it". */
function unchanged(form: Form): Answer {
  return {
    site: { name: form.site.name, city: form.site.city, country: form.site.country, gmp_status: form.site.gmp_status },
    materials: Object.fromEntries(form.materials.map((m) => [m.row_key, { active: m.active, activation_time_days: m.activation_time_days }])),
    issues: Object.fromEntries(form.issues.map((i) => [i.vulnerability_id, { status: i.status, mitigation: i.mitigation }])),
    new_issue: { description: "", type: "V-OTHER", step_code: "" },
    interruption: { from: "", to: "", root_cause_code: "Other", note: "" },
    contact: { ...form.contact },
    sub_tier: Object.fromEntries(
      form.sub_tier.map((r) => [r.row_key, { input_type: r.input_type, source_city: r.source_city, source_country: r.source_country, single_source: r.single_source, remove: false }]),
    ),
    new_sub_tier: [],
    new_documents: [],
  };
}

const EMPTY_SOURCE = { material: "", input: "", input_type: "intermediate", source_name: "", source_city: "", source_country: "", single_source: "N" };

export default function SupplierPage() {
  const { token } = useParams<{ token: string }>();
  const form = useApi(async () => unwrap(await api.GET("/supplier/{token}", { params: { path: { token } } })), [token]);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [name, setName] = useState("");
  const [sent, setSent] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (form.data) {
      setAnswer(unchanged(form.data));
      setName((n) => n || form.data!.contact.name);
    }
  }, [form.data]);

  async function send(body: Answer) {
    setError(null);
    const r = await api.POST("/supplier/{token}", { params: { path: { token } }, body: { answered_by: name, answer: body } });
    if (r.error || !r.data) return setError(problem(r.error));
    setSent(r.data.proposals);
  }

  if (!form.data || !answer) return <Loading error={form.error} loading={form.loading} />;
  const f = form.data;
  const set = (patch: Partial<Answer>) => setAnswer({ ...answer, ...patch });

  if (sent !== null) {
    return (
      <div className="panel supplier-done" role="status">
        <h1>Thank you</h1>
        <p>
          {sent === 0
            ? "You confirmed that everything is unchanged."
            : `We received ${sent} change(s). ${f.company} will review them; you may be contacted if something is unclear.`}
        </p>
        <p className="small muted">You can close this page.</p>
      </div>
    );
  }
  if (f.status !== "open") {
    return (
      <div className="panel supplier-done">
        <h1>{f.status === "answered" ? "Already answered" : "This link has expired"}</h1>
        <p>
          {f.status === "answered"
            ? `This request was answered${f.answered_at ? ` on ${f.answered_at.slice(0, 10)}` : ""}. Thank you.`
            : "Please use the link in the most recent e-mail from us, or contact your account manager."}
        </p>
      </div>
    );
  }

  return (
    <form className="supplier-form" onSubmit={(e) => { e.preventDefault(); send(answer); }}>
      <h1>Confirm your supply data for {f.company}</h1>
      <p>
        Site <b>{f.site.name}</b> ({f.site.site_id}) · please answer by <b>{f.due_on}</b>. Correct anything that is out of
        date. If nothing has changed, one click confirms it.
      </p>
      <div className="row">
        <button type="button" onClick={() => send(unchanged(f))} disabled={!name.trim()}>Nothing has changed: confirm</button>
        <label className="small">Your name<br />
          <input value={name} onChange={(e) => setName(e.target.value)} required aria-label="Your name" />
        </label>
      </div>
      {error && <div className="alert error" role="alert">{error}</div>}

      <fieldset>
        <legend>Your site</legend>
        <div className="grid4">
          {(["name", "city", "country", "gmp_status"] as const).map((k) => (
            <label key={k} className="small">{{ name: "Company / site name", city: "City", country: "Country (2 letters)", gmp_status: "GMP / GDP status" }[k]}<br />
              <input value={answer.site?.[k] ?? ""} onChange={(e) => set({ site: { ...answer.site, [k]: e.target.value } })} />
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend>What you supply to us</legend>
        {f.materials.length === 0 ? <p className="muted small">No supply recorded.</p> : (
          <table className="compact">
            <thead><tr><th>Product</th><th>Step</th><th>Material</th><th>Do you supply it now?</th><th>If not: days needed to restart</th></tr></thead>
            <tbody>
              {f.materials.map((m) => {
                const a = answer.materials?.[m.row_key] ?? { active: m.active, activation_time_days: m.activation_time_days };
                const put = (patch: Partial<typeof a>) => set({ materials: { ...answer.materials, [m.row_key]: { ...a, ...patch } } });
                return (
                  <tr key={m.row_key}>
                    <td>{m.product}</td><td>{m.step}</td><td>{m.material}</td>
                    <td>
                      <select aria-label={`Supplying ${m.material} for ${m.product}`} value={a.active} onChange={(e) => put({ active: e.target.value })}>
                        <option value="Y">Yes</option><option value="N">No</option>
                      </select>
                    </td>
                    <td><input aria-label={`Days to restart ${m.material} for ${m.product}`} inputMode="numeric" value={a.activation_time_days ?? ""} onChange={(e) => put({ activation_time_days: e.target.value })} style={{ width: 90 }} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        {f.key_inputs.length > 0 && (
          <p className="small muted">Also recorded: {f.key_inputs.map((k) => `${k.material} (${k.input_type}) for ${k.group_id}`).join("; ")}. Tell us below if this is wrong.</p>
        )}
      </fieldset>

      <fieldset>
        <legend>Your own sources</legend>
        <p className="small muted" style={{ marginTop: 0 }}>
          Where you get the intermediates and starting materials for what you supply us. This shows us risks further up the chain; it stays confidential.
        </p>
        {f.sub_tier.length > 0 && (
          <table className="compact">
            <thead><tr><th>For</th><th>Input</th><th>Kind</th><th>Company</th><th>City</th><th>Country</th><th>Only source?</th><th>No longer used</th></tr></thead>
            <tbody>
              {f.sub_tier.map((r) => {
                const a = answer.sub_tier?.[r.row_key] ?? { input_type: r.input_type, source_city: r.source_city, source_country: r.source_country, single_source: r.single_source, remove: false };
                const put = (patch: Partial<typeof a>) => set({ sub_tier: { ...answer.sub_tier, [r.row_key]: { ...a, ...patch } } });
                return (
                  <tr key={r.row_key} className={a.remove ? "muted" : ""}>
                    <td>{r.material}</td>
                    <td>{r.input}</td>
                    <td>
                      <select aria-label={`Kind of ${r.input} from ${r.source_name}`} value={a.input_type} onChange={(e) => put({ input_type: e.target.value })}>
                        {f.input_types.map((t) => <option key={t}>{t}</option>)}
                      </select>
                    </td>
                    <td>{r.source_name}</td>
                    <td><input aria-label={`City of ${r.source_name}`} value={a.source_city} onChange={(e) => put({ source_city: e.target.value })} style={{ width: 110 }} /></td>
                    <td><input aria-label={`Country of ${r.source_name}`} value={a.source_country} onChange={(e) => put({ source_country: e.target.value })} style={{ width: 50 }} /></td>
                    <td>
                      <select aria-label={`Only source of ${r.input} from ${r.source_name}`} value={a.single_source} onChange={(e) => put({ single_source: e.target.value })}>
                        <option value="Y">Yes</option><option value="N">No</option>
                      </select>
                    </td>
                    <td><input type="checkbox" aria-label={`${r.input} from ${r.source_name} no longer used`} checked={!!a.remove} onChange={(e) => put({ remove: e.target.checked })} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        {(answer.new_sub_tier ?? []).map((n, i) => {
          const put = (patch: Partial<typeof n>) => set({ new_sub_tier: (answer.new_sub_tier ?? []).map((x, j) => (j === i ? { ...x, ...patch } : x)) });
          return (
            <div key={i} className="grid4" style={{ marginTop: 8 }}>
              <label className="small">For<br />
                <select value={n.material} onChange={(e) => put({ material: e.target.value })}>
                  {f.sub_tier_materials.map((m) => <option key={m}>{m}</option>)}
                </select>
              </label>
              <label className="small">Input<br /><input value={n.input} onChange={(e) => put({ input: e.target.value })} placeholder="e.g. 6-APA" /></label>
              <label className="small">Kind<br />
                <select value={n.input_type} onChange={(e) => put({ input_type: e.target.value })}>{f.input_types.map((t) => <option key={t}>{t}</option>)}</select>
              </label>
              <label className="small">Company<br /><input value={n.source_name} onChange={(e) => put({ source_name: e.target.value })} /></label>
              <label className="small">City<br /><input value={n.source_city} onChange={(e) => put({ source_city: e.target.value })} /></label>
              <label className="small">Country (2 letters)<br /><input value={n.source_country} onChange={(e) => put({ source_country: e.target.value })} /></label>
              <label className="small">Only source?<br />
                <select value={n.single_source} onChange={(e) => put({ single_source: e.target.value })}><option value="N">No</option><option value="Y">Yes</option></select>
              </label>
            </div>
          );
        })}
        {f.sub_tier_materials.length > 0 && (
          <button type="button" className="secondary" style={{ marginTop: 8 }}
            onClick={() => set({ new_sub_tier: [...(answer.new_sub_tier ?? []), { ...EMPTY_SOURCE, material: f.sub_tier_materials[0] }] })}>
            + Add a source
          </button>
        )}
      </fieldset>

      <fieldset>
        <legend>Your certificates and agreements</legend>
        {f.documents.length > 0 ? (
          <ul className="small" style={{ margin: "0 0 6px" }}>
            {f.documents.map((d) => <li key={d.row_key}>{d.doc_type} {d.reference}{d.valid_until && ` · valid until ${d.valid_until}`}</li>)}
          </ul>
        ) : <p className="small muted" style={{ marginTop: 0 }}>None on file with us.</p>}
        {(answer.new_documents ?? []).map((n, i) => {
          const put = (patch: Partial<typeof n>) => set({ new_documents: (answer.new_documents ?? []).map((x, j) => (j === i ? { ...x, ...patch } : x)) });
          return (
            <div key={i} className="grid4" style={{ marginTop: 6 }}>
              <label className="small">Kind<br />
                <select aria-label="Document kind" value={n.doc_type} onChange={(e) => put({ doc_type: e.target.value })}>{f.doc_types.map((t) => <option key={t}>{t}</option>)}</select>
              </label>
              <label className="small">Reference<br /><input aria-label="Document reference" value={n.reference} onChange={(e) => put({ reference: e.target.value })} /></label>
              <label className="small">Issued<br /><input aria-label="Document issued on" type="date" value={n.issued_on} onChange={(e) => put({ issued_on: e.target.value })} /></label>
              <label className="small">Valid until<br /><input aria-label="Document valid until" type="date" value={n.valid_until} onChange={(e) => put({ valid_until: e.target.value })} /></label>
              <label className="small">File<br />
                <input aria-label="Document file" type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (file) put({ file_name: file.name, file_base64: await fileToBase64(file) });
                }} />
              </label>
            </div>
          );
        })}
        <button type="button" className="secondary" style={{ marginTop: 8 }}
          onClick={() => set({ new_documents: [...(answer.new_documents ?? []), { doc_type: f.doc_types[0] ?? "other", reference: "", issued_on: "", valid_until: "", issued_by: "", file_name: "", file_base64: "" }] })}>
          + Send a document
        </button>
      </fieldset>

      <fieldset>
        <legend>Planned interruption</legend>
        <p className="small muted" style={{ marginTop: 0 }}>Maintenance, capacity limits, regulatory actions: anything that will stop or reduce supply. Early notice lets us prevent a shortage.</p>
        <div className="grid4">
          <label className="small">From<br /><input type="date" value={answer.interruption?.from ?? ""} onChange={(e) => set({ interruption: { ...answer.interruption!, from: e.target.value } })} /></label>
          <label className="small">Until (if known)<br /><input type="date" value={answer.interruption?.to ?? ""} onChange={(e) => set({ interruption: { ...answer.interruption!, to: e.target.value } })} /></label>
          <label className="small">Reason<br />
            <select value={answer.interruption?.root_cause_code ?? "Other"} onChange={(e) => set({ interruption: { ...answer.interruption!, root_cause_code: e.target.value } })}>
              {f.root_causes.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <label className="small">Details<br /><input value={answer.interruption?.note ?? ""} onChange={(e) => set({ interruption: { ...answer.interruption!, note: e.target.value } })} /></label>
        </div>
      </fieldset>

      <fieldset>
        <legend>Open issues we have recorded at your site</legend>
        {f.issues.length === 0 ? <p className="muted small">None.</p> : f.issues.map((i) => {
          const a = answer.issues?.[i.vulnerability_id] ?? { status: i.status, mitigation: i.mitigation };
          const put = (patch: Partial<typeof a>) => set({ issues: { ...answer.issues, [i.vulnerability_id]: { ...a, ...patch } } });
          return (
            <div key={i.vulnerability_id} className="grid4" style={{ alignItems: "end", marginBottom: 6 }}>
              <div className="small" style={{ gridColumn: "span 2" }}><b>{i.vulnerability_id}</b> {i.description}</div>
              <label className="small">Status<br />
                <select value={a.status} onChange={(e) => put({ status: e.target.value })}><option value="open">open</option><option value="mitigated">mitigated</option></select>
              </label>
              <label className="small">What is being done<br /><input value={a.mitigation ?? ""} onChange={(e) => put({ mitigation: e.target.value })} /></label>
            </div>
          );
        })}
        <div className="grid4" style={{ alignItems: "end" }}>
          <label className="small" style={{ gridColumn: "span 3" }}>A new issue we should know about (optional)<br />
            <input value={answer.new_issue?.description ?? ""} onChange={(e) => set({ new_issue: { ...answer.new_issue!, description: e.target.value } })} style={{ width: "100%" }} />
          </label>
          <label className="small">Kind<br />
            <select value={answer.new_issue?.type ?? "V-OTHER"} onChange={(e) => set({ new_issue: { ...answer.new_issue!, type: e.target.value } })}>
              {f.vulnerability_types.map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
        </div>
      </fieldset>

      <fieldset>
        <legend>Your contact details</legend>
        <div className="grid4">
          {(["name", "email", "phone"] as const).map((k) => (
            <label key={k} className="small">{{ name: "Contact person", email: "E-mail", phone: "Phone" }[k]}<br />
              <input value={answer.contact?.[k] ?? ""} onChange={(e) => set({ contact: { ...answer.contact, [k]: e.target.value } })} />
            </label>
          ))}
        </div>
      </fieldset>

      <div className="row">
        <button type="submit" disabled={!name.trim()}>Send my answers</button>
        <span className="small muted">Your answers go to {f.company} for review. Nothing else is shared.</span>
      </div>
    </form>
  );
}
