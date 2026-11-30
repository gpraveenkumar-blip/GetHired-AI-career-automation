import { useState } from "react";
import { Copy, Download, FileText } from "lucide-react";
import { api } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, Field, PageHeader } from "../components/UI.jsx";

export default function Emails() {
  const templates = useApi(() => api.emailTemplates());
  const [form, setForm] = useState({ template: "fresher", company: "", job_title: "",
    job_description: "", hiring_manager: "", source: "LinkedIn", years_experience: "", tone: "professional" });
  const [result, setResult] = useState(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  function set(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function generate(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const created = await api.generateEmail({
        ...form,
        job_description: form.job_description || undefined,
        hiring_manager: form.hiring_manager || undefined,
        years_experience: form.years_experience || undefined,
      });
      setResult(created);
      setSubject(created.subject);
      setBody(created.body);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`);
    setNotice("Copied the edited email to clipboard.");
  }

  function downloadText() {
    const blob = new Blob([`Subject: ${subject}\n\n${body}`], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `email_${result?.template || "application"}.txt`;
    link.click();
    URL.revokeObjectURL(url);
  }

  async function downloadOffice(format) {
    setExporting(true);
    setError("");
    try {
      const blob = await api.exportEmail({ subject, body }, format);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = format === "pdf" ? "gethired_application_email.pdf" : "gethired_application_email.docx";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setExporting(false);
    }
  }

  return (
    <div>
      <PageHeader title="Email Templates"
        description="Use your course PDF's fresher, experienced-candidate and interview follow-up templates. Edit the generated email before exporting." />
      <Alert>{error}</Alert>
      <div className="mb-3"><Alert type="success">{notice}</Alert></div>

      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={generate} className="card space-y-3 lg:col-span-2">
          <Field label="Template">
            <select className="input" value={form.template} onChange={(e) => set("template", e.target.value)}>
              {(templates.data || []).map((t) => (
                <option key={t.key} value={t.key}>{t.label}</option>
              ))}
            </select>
          </Field>
          <Field label="Company"><input className="input" required value={form.company} onChange={(e) => set("company", e.target.value)} /></Field>
          <Field label="Job title"><input className="input" required value={form.job_title} onChange={(e) => set("job_title", e.target.value)} /></Field>
          <Field label="Hiring manager (follow-up only)"><input className="input" value={form.hiring_manager} onChange={(e) => set("hiring_manager", e.target.value)} /></Field>
          <Field label="Where you found the posting"><input className="input" value={form.source} onChange={(e) => set("source", e.target.value)} /></Field>
          <Field label="Years of experience (experienced template)"><input className="input" value={form.years_experience} onChange={(e) => set("years_experience", e.target.value)} placeholder="Only enter verified experience" /></Field>
          <Field label="Tone">
            <select className="input" value={form.tone} onChange={(e) => set("tone", e.target.value)}>
              <option value="professional">Professional</option><option value="concise">Concise</option><option value="warm">Warm</option>
            </select>
          </Field>
          <Field label="Job description (optional)" hint="Helps align the email with the role. Company-specific claims are not invented.">
            <textarea className="input min-h-[120px]" value={form.job_description} onChange={(e) => set("job_description", e.target.value)} />
          </Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Writing…" : "Generate email"}</button>
        </form>

        <div className="lg:col-span-3">
          {!result ? (
            <div className="card text-sm text-slate-600">
              Pick one of the three supplied templates, enter the company and role, and GetHired will fill it using your verified career profile. You can edit the subject and message before copying or exporting.
            </div>
          ) : (
            <div className="card">
              <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold">Edit your application email</h3>
                  <p className="text-xs text-slate-500">
                    {result.provider_key ? `${result.provider_key} · ${result.model_id}` : "template fill (no AI provider needed)"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button className="btn-secondary" type="button" onClick={copy}><Copy className="h-4 w-4" /> Copy</button>
                  <button className="btn-secondary" type="button" onClick={downloadText}><Download className="h-4 w-4" /> TXT</button>
                  <button className="btn-secondary" type="button" disabled={exporting} onClick={() => downloadOffice("pdf")}><FileText className="h-4 w-4" /> PDF</button>
                  <button className="btn-secondary" type="button" disabled={exporting} onClick={() => downloadOffice("docx")}><FileText className="h-4 w-4" /> DOCX</button>
                </div>
              </div>
              <Field label="Subject"><input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} /></Field>
              <Field label="Email body"><textarea className="input mt-1 min-h-[420px] whitespace-pre-wrap" value={body} onChange={(e) => setBody(e.target.value)} /></Field>
              {result.unfilled_placeholders?.length > 0 && (
                <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  Review these details manually: {result.unfilled_placeholders.join(", ")}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
