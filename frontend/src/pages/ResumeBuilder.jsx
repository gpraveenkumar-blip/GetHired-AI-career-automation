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
  const documents = useApi(() => api.listDocuments());
  const jobs = useApi(() => api.listJobs());
  const [notice, setNotice] = useState("");
  const [ats, setAts] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [originalDocumentId, setOriginalDocumentId] = useState("");
  const [proposal, setProposal] = useState(null);
  const [decisions, setDecisions] = useState({});
  const [atsBusy, setAtsBusy] = useState(false);
  const [form, setForm] = useState({ job_title: "", company: "", job_description: "",
    job_description_id: "", role_type: "software_engineer", template: "" });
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
        job_description_id: form.job_description_id || undefined,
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

  async function planTailoring() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const created = await api.tailorPlan({
        job_title: form.job_title || undefined,
        company: form.company || undefined,
        job_description: form.job_description || undefined,
        job_description_id: form.job_description_id || undefined,
        role_type: form.role_type,
        template: form.template || undefined,
      });
      setProposal(created);
      const initial = {};
      created.sections.forEach((section) => {
        initial[section.id] = { approved: false, edited_text: "" };
      });
      setDecisions(initial);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function toggleSection(section) {
    setDecisions((prev) => ({
      ...prev,
      [section.id]: {
        approved: !prev[section.id]?.approved,
        edited_text: prev[section.id]?.edited_text || "",
      },
    }));
  }

  function editSection(section, text) {
    setDecisions((prev) => ({
      ...prev,
      [section.id]: { approved: true, edited_text: text },
    }));
  }

  async function approveTailoring() {
    setBusy(true);
    setError("");
    try {
      const payload = {
        decisions: Object.entries(decisions).map(([id, value]) => ({
          id, approved: value.approved, edited_text: value.edited_text || undefined,
        })),
      };
      const result = await api.approveTailor(proposal.id, payload);
      setProposal(null);
      setResult(result.resume);
      setAts(null);
      setComparison(null);
      setNotice(`Saved as a new resume version with ${result.approved_sections.length} approved change(s).`);
      await resumes.refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function rejectTailoring() {
    setBusy(true);
    try {
      await api.rejectTailor(proposal.id);
      setProposal(null);
      setNotice("Proposal rejected. Your profile and resumes are unchanged.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function checkAts() {
    if (!result) return;
    setAtsBusy(true);
    setError("");
    try {
      setAts(await api.scoreResume({
        resume_id: result.id,
        description: form.job_description || undefined,
        job_description_id: form.job_description_id || undefined,
      }));
    } catch (err) {
      setError(err.message);
    } finally {
      setAtsBusy(false);
    }
  }

  async function uploadOriginalResume(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const uploaded = await api.uploadResume(file);
      setOriginalDocumentId(uploaded.document.id);
      await documents.refresh();
      setNotice(`Original resume uploaded: ${uploaded.document.filename}. Review/import its extracted profile before tailoring.`);
      setAts(null);
      setComparison(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function compareOriginalAndTailored() {
    if (!result || !originalDocumentId) return;
    setAtsBusy(true);
    setError("");
    try {
      const resultComparison = await api.compareResumes({
        original_document_id: originalDocumentId,
        tailored_resume_id: result.id,
        description: form.job_description || undefined,
        job_description_id: form.job_description_id || undefined,
      });
      setComparison(resultComparison);
    } catch (err) {
      setError(err.message);
    } finally {
      setAtsBusy(false);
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
          <Field label="Saved job description" hint="Optional: select a JD you already analyzed in Job Analyzer, or paste one below.">
            <select className="input" value={form.job_description_id} onChange={(e) => set("job_description_id", e.target.value)}>
              <option value="">Use pasted job description</option>
              {(jobs.data || []).map((job) => <option key={job.id} value={job.id}>{job.title}{job.company ? ` — ${job.company}` : ""}</option>)}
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
          <Field label="Original uploaded resume for ATS comparison" hint="Upload here or select a resume already stored in Documents.">
            <select className="input" value={originalDocumentId} onChange={(e) => setOriginalDocumentId(e.target.value)}>
              <option value="">Select original uploaded resume</option>
              {(documents.data?.items || []).filter((doc) => doc.kind === "resume" && doc.status === "extracted").map((doc) => (
                <option key={doc.id} value={doc.id}>{doc.filename} · {doc.status}</option>
              ))}
            </select>
            <input className="mt-2 block w-full text-xs text-slate-600" type="file" accept=".pdf,.docx,.txt" onChange={uploadOriginalResume} />
          </Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Generating…" : "Generate resume"}</button>
          <button type="button" className="btn-secondary w-full" onClick={planTailoring}
            disabled={busy || (!form.job_description.trim() && !form.job_description_id)}>
            Tailor with approval (preview changes)
          </button>
          <p className="text-xs text-slate-500">
            The generator never invents employers, dates, metrics or skills. Anything unsupported is removed and logged.
          </p>
        </form>

        <div className="lg:col-span-3">
          {proposal && (
            <div className="card mb-6">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold">Review before saving — {proposal.title}</h3>
                  <p className="mt-1 text-sm text-slate-600">
                    Tick a section to use the proposed wording, or edit it. Unticked sections keep your
                    profile's original text. Nothing is saved until you approve.
                  </p>
                </div>
                <div className="flex gap-2">
                  <button className="btn-secondary" onClick={rejectTailoring} disabled={busy}>Reject</button>
                  <button className="btn-primary" onClick={approveTailoring} disabled={busy}>Approve &amp; save</button>
                </div>
              </div>

              <div className="mt-4 space-y-4">
                {proposal.sections.filter((section) => section.changed).map((section) => (
                  <div key={section.id} className="rounded-lg border border-slate-200 p-3">
                    <label className="flex items-center gap-2 text-sm font-medium text-slate-800">
                      <input type="checkbox" checked={Boolean(decisions[section.id]?.approved)}
                        onChange={() => toggleSection(section)} />
                      {section.label}
                    </label>
                    <div className="mt-2 grid gap-2 text-xs sm:grid-cols-2">
                      <div>
                        <p className="font-medium text-slate-500">Original</p>
                        <p className="mt-1 whitespace-pre-line text-slate-600">
                          {Array.isArray(section.original) ? section.original.join("\n") : section.original || "—"}
                        </p>
                      </div>
                      <div>
                        <p className="font-medium text-slate-500">Proposed (editable)</p>
                        <textarea className="input mt-1 min-h-[70px] text-xs"
                          value={decisions[section.id]?.edited_text || (
                            Array.isArray(section.proposed) ? section.proposed.join("\n") : section.proposed || "")}
                          onChange={(event) => editSection(section, event.target.value)} />
                      </div>
                    </div>
                  </div>
                ))}
                {proposal.sections.filter((section) => section.changed).length === 0 && (
                  <p className="text-sm text-slate-500">
                    The AI did not propose changes beyond your current profile.
                  </p>
                )}
              </div>
            </div>
          )}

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
                  <button className="btn-secondary" onClick={checkAts} disabled={atsBusy || (!form.job_description && !form.job_description_id)}>
                    {atsBusy ? "Scoring…" : "ATS score"}
                  </button>
                  <button className="btn-secondary" onClick={compareOriginalAndTailored}
                    disabled={atsBusy || !originalDocumentId || (!form.job_description && !form.job_description_id)}>
                    Compare original vs tailored
                  </button>
                </div>
              </div>

              <div className="mt-4 space-y-4 text-sm">
                <div>
                  <p className="font-medium text-brand-700">{content?.headline}</p>
                  {content?.objective && <p className="mt-1 text-slate-700"><strong>Career objective:</strong> {content.objective}</p>}
                  {content?.summary && <p className="mt-1 text-slate-700">{content.summary}</p>}
                </div>
                {(content?.technical_skills || content?.skills || []).length > 0 && (
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Technical skills</p>
                    <div className="flex flex-wrap gap-1.5">
                      {(content.technical_skills || content.skills).map((skill) => <span key={skill} className="badge bg-brand-50 text-brand-700">{skill}</span>)}
                    </div>
                  </div>
                )}
                {content?.soft_skills?.length > 0 && (
                  <div><p className="mb-1 text-xs font-semibold uppercase text-slate-500">Soft skills</p>
                    <div className="flex flex-wrap gap-1.5">{content.soft_skills.map((skill) => <span key={skill} className="badge bg-violet-50 text-violet-700">{skill}</span>)}</div>
                  </div>
                )}
                {content?.experience?.map((role) => (
                  <div key={`${role.company}-${role.title}`}>
                    <p className="font-medium text-slate-800">{role.title} {role.company && `· ${role.company}`}</p>
                    {(role.employment_type || role.dates) && <p className="text-xs text-slate-500">{[role.employment_type, role.dates].filter(Boolean).join(" · ")}</p>}
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
                      {(role.bullets || []).map((bullet, index) => <li key={index}>{bullet}</li>)}
                    </ul>
                  </div>
                ))}
                {content?.projects?.map((project) => (
                  <div key={project.name}>
                    <p className="font-medium text-slate-800">{project.name}{project.technologies?.length ? ` · ${project.technologies.join(", ")}` : ""}</p>
                    {(project.role || project.duration) && <p className="text-xs text-slate-500">{[project.role, project.duration].filter(Boolean).join(" · ")}</p>}
                    {project.description && <p className="mt-1 text-slate-700">{project.description}</p>}
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-700">
                      {(project.bullets || []).map((bullet, index) => <li key={index}>{bullet}</li>)}
                    </ul>
                  </div>
                ))}
                {content?.certifications?.length > 0 && <div><p className="mb-1 text-xs font-semibold uppercase text-slate-500">Certifications</p><ul className="list-disc pl-5">{content.certifications.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
                {content?.achievements?.length > 0 && <div><p className="mb-1 text-xs font-semibold uppercase text-slate-500">Achievements</p><ul className="list-disc pl-5">{content.achievements.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
                {content?.workshops_presentations?.length > 0 && <div><p className="mb-1 text-xs font-semibold uppercase text-slate-500">Workshops & presentations</p><ul className="list-disc pl-5">{content.workshops_presentations.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
                {content?.extracurricular?.length > 0 && <div><p className="mb-1 text-xs font-semibold uppercase text-slate-500">Extracurricular activities</p><ul className="list-disc pl-5">{content.extracurricular.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}
                {ats && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm">
                    <div className="flex items-center justify-between">
                      <p className="font-medium text-slate-800">Estimated ATS compatibility</p>
                      <span className="text-xl font-semibold text-brand-600">{ats.overall_score}/100</span>
                    </div>
                    <div className="mt-2 grid gap-1 text-xs text-slate-600 sm:grid-cols-2">
                      {Object.entries(ats.subscores).map(([key, item]) => (
                        <div key={key} className="flex justify-between gap-2">
                          <span>{key.replace(/_/g, " ")}</span>
                          <span>{item.score} / {item.weight}</span>
                        </div>
                      ))}
                    </div>
                    {ats.missing_keywords?.length > 0 && (
                      <p className="mt-2 text-xs text-slate-700">
                        Missing keywords: {ats.missing_keywords.slice(0, 8).join(", ")}
                      </p>
                    )}
                    <p className="mt-2 text-[11px] text-slate-500">{ats.disclaimer}</p>
                  </div>
                )}

                {comparison && (
                  <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-4 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div><p className="font-semibold text-slate-900">Original vs tailored resume</p>
                        <p className="text-xs text-slate-600">Estimated ATS compatibility against the same job description.</p></div>
                      <span className={`text-lg font-bold ${comparison.delta >= 0 ? "text-emerald-700" : "text-amber-700"}`}>
                        {comparison.delta >= 0 ? "+" : ""}{comparison.delta} points
                      </span>
                    </div>
                    <div className="mt-3 grid gap-3 sm:grid-cols-2">
                      <div className="rounded-lg bg-white p-3"><p className="text-xs text-slate-500">Original</p>
                        <p className="text-2xl font-bold text-slate-800">{comparison.original.overall_score}/100</p></div>
                      <div className="rounded-lg bg-white p-3"><p className="text-xs text-slate-500">Tailored</p>
                        <p className="text-2xl font-bold text-brand-700">{comparison.tailored.overall_score}/100</p></div>
                    </div>
                    {comparison.newly_matched_keywords?.length > 0 && <p className="mt-3 text-xs text-slate-700"><strong>Newly matched keywords:</strong> {comparison.newly_matched_keywords.join(", ")}</p>}
                    {comparison.remaining_gaps?.length > 0 && <p className="mt-2 text-xs text-slate-700"><strong>Remaining gaps:</strong> {comparison.remaining_gaps.join(", ")}</p>}
                    <p className="mt-2 text-[11px] text-slate-500">{comparison.disclaimer}</p>
                  </div>
                )}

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
