import { useState } from "react";
import { Download, Trash2 } from "lucide-react";
import { api, downloadFile } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, EmptyState, Field, PageHeader, Spinner } from "../components/UI.jsx";

export default function CoverLetter() {
  const letters = useApi(() => api.listCoverLetters());
  const resumes = useApi(() => api.listResumes());
  const [form, setForm] = useState({ company: "", job_title: "", job_description: "", resume_id: "", tone: "professional" });
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function set(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function generate(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api.generateCoverLetter({
        company: form.company,
        job_title: form.job_title,
        job_description: form.job_description || undefined,
        resume_id: form.resume_id || undefined,
        tone: form.tone,
      });
      setResult(created);
      await letters.refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id) {
    if (!window.confirm("Delete this cover letter?")) return;
    try {
      await api.deleteCoverLetter(id);
      if (result?.id === id) setResult(null);
      await letters.refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <PageHeader title="Cover Letter" description="A short, specific letter built from the same verified facts as your resume." />
      <Alert>{error}</Alert>

      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={generate} className="card space-y-3 lg:col-span-2">
          <Field label="Company"><input className="input" required value={form.company} onChange={(e) => set("company", e.target.value)} /></Field>
          <Field label="Job title"><input className="input" required value={form.job_title} onChange={(e) => set("job_title", e.target.value)} /></Field>
          <Field label="Job description" hint="Required so the letter can be tailored.">
            <textarea className="input min-h-[160px]" required value={form.job_description} onChange={(e) => set("job_description", e.target.value)} />
          </Field>
          <Field label="Link a generated resume (optional)">
            <select className="input" value={form.resume_id} onChange={(e) => set("resume_id", e.target.value)}>
              <option value="">None</option>
              {(resumes.data?.items || []).map((resume) => (
                <option key={resume.id} value={resume.id}>{resume.title}</option>
              ))}
            </select>
          </Field>
          <Field label="Tone">
            <select className="input" value={form.tone} onChange={(e) => set("tone", e.target.value)}>
              <option value="professional">Professional</option>
              <option value="warm">Warm</option>
              <option value="direct">Direct</option>
            </select>
          </Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Writing…" : "Generate letter"}</button>
        </form>

        <div className="lg:col-span-3">
          {!result ? (
            <EmptyState title="No letter selected" description="Generate one, or open a saved letter below." />
          ) : (
            <div className="card">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-900">{result.job_title} · {result.company}</h3>
                  <p className="text-xs text-slate-500">{result.provider_key} · {result.model_id}</p>
                </div>
                <div className="flex gap-2">
                  <button className="btn-secondary" onClick={() => downloadFile(`/cover-letters/${result.id}/download?format=pdf`, `cover_letter_${result.id}.pdf`)}>
                    <Download className="h-4 w-4" /> PDF
                  </button>
                  <button className="btn-secondary" onClick={() => downloadFile(`/cover-letters/${result.id}/download?format=docx`, `cover_letter_${result.id}.docx`)}>
                    <Download className="h-4 w-4" /> DOCX
                  </button>
                </div>
              </div>
              <div className="mt-4 whitespace-pre-line text-sm leading-relaxed text-slate-700">{result.body}</div>
            </div>
          )}

          <div className="mt-6">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">Saved letters</h3>
            {letters.loading ? <Spinner /> : !letters.data?.items?.length ? (
              <p className="text-sm text-slate-500">Nothing saved yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
                {letters.data.items.map((item) => (
                  <li key={item.id} className="flex items-center justify-between gap-2 px-4 py-3 text-sm">
                    <button className="text-left" onClick={() => setResult(item)}>
                      <span className="font-medium text-slate-800">{item.job_title} · {item.company}</span>
                      <span className="block text-xs text-slate-500">{new Date(item.created_at).toLocaleString()}</span>
                    </button>
                    <button className="btn-danger" onClick={() => remove(item.id)} aria-label="Delete letter"><Trash2 className="h-4 w-4" /></button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
