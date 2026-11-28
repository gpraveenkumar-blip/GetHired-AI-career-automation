import { useState } from "react";
import { Download, FileText, Trash2 } from "lucide-react";
import { api, downloadFile } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, EmptyState, Field, PageHeader, Spinner } from "../components/UI.jsx";

const ROLES = [
  ["software_engineer", "Software engineer"],
  ["ai_ml_engineer", "AI/ML engineer"],
  ["generative_ai_engineer", "Generative AI engineer"],
  ["llm_engineer", "LLM engineer"],
  ["rag_engineer", "RAG engineer"],
  ["data_scientist", "Data scientist"],
  ["python_developer", "Python developer"],
  ["full_stack_developer", "Full-stack developer"],
  ["computer_vision_engineer", "Computer vision engineer"],
  ["fresher", "Fresher"],
  ["experienced", "Experienced professional"],
];

export default function ResumeBuilder() {
  const resumes = useApi(() => api.listResumes());
  const templates = useApi(() => api.resumeTemplates());
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({ job_title: "", company: "", job_description: "",
    role_type: "software_engineer", template: "" });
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
      const created = await api.generateResume({
        ...form,
        job_title: form.job_title || undefined,
        company: form.company || undefined,
        job_description: form.job_description || undefined,
        template: form.template || undefined,
      });
      setResult(created);
      await resumes.refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id) {
    if (!window.confirm("Delete this resume version?")) return;
    try {
      await api.deleteResume(id);
      if (result?.id === id) setResult(null);
      await resumes.refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  const content = result?.content;

  return (
    <div>
      <PageHeader title="Resume Builder"
        description="Tailor your verified profile to a specific job. Every claim is checked against your profile before export." />
      <Alert>{error}</Alert>
      <div className="mb-3"><Alert type="success">{notice}</Alert></div>

      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={generate} className="card space-y-3 lg:col-span-2">
          <Field label="Target job title"><input className="input" value={form.job_title} onChange={(e) => set("job_title", e.target.value)} /></Field>
          <Field label="Company"><input className="input" value={form.company} onChange={(e) => set("company", e.target.value)} /></Field>
          <Field label="Role profile">
            <select className="input" value={form.role_type} onChange={(e) => set("role_type", e.target.value)}>
              {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </Field>
          <Field label="Resume template" hint="Applies to both PDF and DOCX. Pin one to keep every resume identical.">
            <div className="flex gap-2">
              <select className="input" value={form.template} onChange={(e) => set("template", e.target.value)}>
                <option value="">Account default (classic)</option>
                {(templates.data || []).map((template) => (
                  <option key={template.key} value={template.key}>{template.label} — {template.description}</option>
                ))}
              </select>
              <button type="button" className="btn-secondary whitespace-nowrap" disabled={!form.template}
                onClick={async () => {
                  setError("");
                  try {
                    await api.setResumeTemplate(form.template);
                    setNotice(`Default template saved: ${form.template}.`);
                  } catch (err) {
                    setError(err.message);
                  }
                }}>
                Set default
              </button>
            </div>
          </Field>
          <Field label="Job description" hint="Paste the posting. This drives keyword matching.">
            <textarea className="input min-h-[180px]" value={form.job_description} onChange={(e) => set("job_description", e.target.value)} />
          </Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Generating…" : "Generate resume"}</button>
          <p className="text-xs text-slate-500">
            The generator never invents employers, dates, metrics or skills. Anything unsupported is removed and logged.
          </p>
        </form>

        <div className="lg:col-span-3">
          {!result ? (
            <EmptyState title="No resume selected" description="Generate one, or pick a saved version below." />
          ) : (
            <div className="card">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-900">{result.title}</h3>
                  <p className="text-xs text-slate-500">
                    {result.provider_key} · {result.model_id} · v{result.version}
                    {content?.template ? ` · ${content.template} template` : ""}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button className="btn-secondary" onClick={() => downloadFile(`/resumes/${result.id}/download?format=pdf`, `resume_${result.id}.pdf`)}>
                    <Download className="h-4 w-4" /> PDF
                  </button>
                  <button className="btn-secondary" onClick={() => downloadFile(`/resumes/${result.id}/download?format=docx`, `resume_${result.id}.docx`)}>
                    <Download className="h-4 w-4" /> DOCX
                  </button>
                </div>
              </div>

              <div className="mt-4 space-y-4 text-sm">
                <div>
                  <p className="font-medium text-brand-700">{content?.headline}</p>
                  <p className="mt-1 text-slate-700">{content?.summary}</p>
                </div>
                {content?.skills?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {content.skills.map((skill) => <span key={skill} className="badge bg-brand-50 text-brand-700">{skill}</span>)}
                  </div>
                )}
                {content?.experience?.map((role) => (
                  <div key={`${role.company}-${role.title}`}>
                    <p className="font-medium text-slate-800">{role.title} {role.company && `· ${role.company}`}</p>
                    {role.dates && <p className="text-xs text-slate-500">{role.dates}</p>}
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
                      {(role.bullets || []).map((bullet, index) => <li key={index}>{bullet}</li>)}
                    </ul>
                  </div>
                ))}
                {content?.projects?.map((project) => (
                  <div key={project.name}>
                    <p className="font-medium text-slate-800">{project.name}</p>
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
                      {(project.bullets || []).map((bullet, index) => <li key={index}>{bullet}</li>)}
                    </ul>
                  </div>
                ))}
                {content?.validation?.removed_items?.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                    <p className="font-medium">
                      {content.validation.removed_items.length} claim(s) removed to keep this resume factual
                    </p>
                    <p className="mt-1 text-xs text-amber-800">
                      These lines were not supported by your profile, so they were dropped instead of invented:
                    </p>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-xs">
                      {content.validation.removed_items.slice(0, 5).map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="mt-6">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">Saved versions</h3>
            {resumes.loading ? <Spinner /> : !resumes.data?.items?.length ? (
              <p className="text-sm text-slate-500">Nothing saved yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
                {resumes.data.items.map((item) => (
                  <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
                    <button className="text-left" onClick={() => setResult(item)}>
                      <span className="flex items-center gap-2 font-medium text-slate-800">
                        <FileText className="h-4 w-4 text-brand-600" /> {item.title}
                      </span>
                      <span className="text-xs text-slate-500">{new Date(item.created_at).toLocaleString()} · v{item.version}</span>
                    </button>
                    <button className="btn-danger" onClick={() => remove(item.id)} aria-label="Delete resume"><Trash2 className="h-4 w-4" /></button>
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
