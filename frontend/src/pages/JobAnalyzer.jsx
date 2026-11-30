import { useState } from "react";
import { api, downloadFile } from "../services/api.js";
import { Alert, Field, PageHeader } from "../components/UI.jsx";
import FileDropzone from "../components/FileDropzone.jsx";

export default function JobAnalyzer() {
  const [form, setForm] = useState({ job_title: "", company: "", description: "" });
  const [analysis, setAnalysis] = useState(null);
  const [jobDescriptionId, setJobDescriptionId] = useState(null);
  const [match, setMatch] = useState(null);
  const [busy, setBusy] = useState(false);
  const [plan, setPlan] = useState(null);
  const [selected, setSelected] = useState([]);
  const [rebuilt, setRebuilt] = useState(null);
  const [table, setTable] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function analyze(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    setMatch(null);
    try {
      const result = await api.analyzeJob({ ...form, save: true });
      setAnalysis(result);
      setJobDescriptionId(result.job_description_id || null);
      setNotice(result.warning || "");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function runMatch() {
    setBusy(true);
    setError("");
    try {
      const result = await api.matchJob(jobDescriptionId
        ? { job_description_id: jobDescriptionId }
        : { description: form.description });
      setMatch(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function loadTable() {
    setBusy(true);
    setError("");
    try {
      setTable(await api.requirementTable(jobDescriptionId
        ? { job_description_id: jobDescriptionId }
        : { description: form.description }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function buildPlan() {
    setBusy(true);
    setError("");
    setRebuilt(null);
    try {
      const result = await api.gapPlan({
        job_description_id: jobDescriptionId || undefined,
        description: jobDescriptionId ? undefined : form.description,
        job_title: form.job_title || undefined,
        company: form.company || undefined,
      });
      setPlan(result);
      // Pre-tick only the skills the profile already has evidence for.
      setSelected(result.skills
        .filter((s) => !s.already_in_profile && s.safe_to_claim)
        .map((s) => s.skill));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function toggleSkill(skill) {
    setSelected((prev) => prev.includes(skill)
      ? prev.filter((s) => s !== skill)
      : [...prev, skill]);
  }

  async function approvePlan() {
    setBusy(true);
    setError("");
    try {
      const result = await api.applyGapPlan({
        job_description_id: jobDescriptionId || undefined,
        description: jobDescriptionId ? undefined : form.description,
        job_title: form.job_title || undefined,
        company: form.company || undefined,
        approved_skills: selected,
      });
      setRebuilt(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function uploadAndAnalyze(file) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const uploaded = await api.uploadJobDescription(file);
      const analyzed = await api.analyzeJob({
        document_id: uploaded.document.id,
        job_title: form.job_title || undefined,
        company: form.company || undefined,
        save: true,
      });
      setAnalysis(analyzed);
      setJobDescriptionId(analyzed.job_description_id || null);
      setMatch(null);
      setTable(null);
      setPlan(null);
      setNotice(`Uploaded and analyzed ${uploaded.document.filename}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <PageHeader title="Job Analyzer" description="See what a posting actually asks for, and where your profile stands." />
      <Alert>{error}</Alert>
      <div className="mb-3"><Alert type="success">{notice}</Alert></div>

      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={analyze} className="card space-y-3 lg:col-span-2">
          <Field label="Job title"><input className="input" value={form.job_title} onChange={(e) => setForm((p) => ({ ...p, job_title: e.target.value }))} /></Field>
          <Field label="Company"><input className="input" value={form.company} onChange={(e) => setForm((p) => ({ ...p, company: e.target.value }))} /></Field>
          <div className="rounded-lg border border-dashed border-slate-300 p-3">
            <p className="mb-2 text-sm font-medium text-slate-700">Or upload a job description</p>
            <FileDropzone label="Drop a JD PDF or DOCX here" busy={busy} onFile={uploadAndAnalyze} />
            {jobDescriptionId && <p className="mt-2 text-xs text-emerald-700">Saved job description linked to this analysis.</p>}
          </div>
          <Field label="Job description" hint="Paste the posting (at least 30 characters) or upload a PDF/DOCX above.">
            <textarea className="input min-h-[220px]" value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} />
          </Field>
          <div className="flex gap-2">
            <button className="btn-primary flex-1" disabled={busy}>{busy ? "Analysing…" : "Analyse"}</button>
            <button type="button" className="btn-secondary" onClick={runMatch} disabled={busy || (!jobDescriptionId && form.description.length < 30)}>
              Match profile
            </button>
            <button type="button" className="btn-secondary" onClick={buildPlan} disabled={busy || (!jobDescriptionId && form.description.length < 30)}>
              Plan fixes
            </button>
            <button type="button" className="btn-secondary" onClick={loadTable} disabled={busy || (!jobDescriptionId && form.description.length < 30)}>
              Requirement table
            </button>
          </div>
        </form>

        <div className="space-y-6 lg:col-span-3">
          {analysis && (
            <div className="card">
              <h3 className="font-semibold">What the posting asks for</h3>
              <p className="mt-1 text-sm text-slate-600">{analysis.analysis.role_summary}</p>
              <div className="mt-3">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Required skills</p>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {analysis.analysis.required_skills.map((skill) => <span key={skill} className="badge bg-brand-50 text-brand-700">{skill}</span>)}
                </div>
              </div>
              {analysis.analysis.preferred_skills?.length > 0 && (
                <div className="mt-3">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Preferred</p>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {analysis.analysis.preferred_skills.map((skill) => <span key={skill} className="badge bg-violet-500/10 text-violet-600">{skill}</span>)}
                  </div>
                </div>
              )}
              {[
                ["Mandatory", analysis.analysis.mandatory_requirements],
                ["Preferred", analysis.analysis.preferred_requirements],
                ["Technical", analysis.analysis.technical_skills],
                ["Soft skills", analysis.analysis.soft_skills],
                ["Education", analysis.analysis.education],
                ["Experience", analysis.analysis.experience],
              ].filter(([, items]) => items && items.length > 0).map(([label, items]) => (
                <div key={label} className="mt-3">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-700">
                    {items.slice(0, 6).map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </div>
              ))}

              {analysis.analysis.responsibilities?.length > 0 && (
                <div className="mt-3">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Responsibilities</p>
                  <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                    {analysis.analysis.responsibilities.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}

          {match && (
            <div className="card">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold">Profile match</h3>
                <span className="text-2xl font-semibold text-brand-600">{match.match_score}%</span>
              </div>
              <p className="mt-1 text-sm text-slate-600">{match.explanation}</p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Matched</p>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {match.matched_skills.length ? match.matched_skills.map((skill) => (
                      <span key={skill} className="badge bg-emerald-50 text-emerald-700">{skill}</span>
                    )) : <span className="text-sm text-slate-500">None yet</span>}
                  </div>
                </div>
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Gaps</p>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {match.missing_skills.length ? match.missing_skills.map((skill) => (
                      <span key={skill} className="badge bg-red-50 text-red-700">{skill}</span>
                    )) : <span className="text-sm text-slate-500">No gaps detected</span>}
                  </div>
                </div>
              </div>
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-700">
                {match.recommendations.map((item) => <li key={item}>{item}</li>)}
              </ul>
              <p className="mt-3 text-xs text-slate-500">{match.disclaimer}</p>
            </div>
          )}

          {table && (
            <div className="card">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold">Requirement comparison</h3>
                <span className="text-sm text-slate-600">
                  {table.summary.matched} matched · {table.summary.in_profile_not_resume} to add ·{" "}
                  {table.summary.missing} gaps
                </span>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="min-w-full text-left text-xs">
                  <thead className="text-slate-500">
                    <tr>
                      <th className="py-1 pr-3">Requirement</th>
                      <th className="py-1 pr-3">In profile</th>
                      <th className="py-1 pr-3">In resume</th>
                      <th className="py-1">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {table.rows.slice(0, 20).map((row) => (
                      <tr key={`${row.requirement}-${row.category}`}>
                        <td className="py-1.5 pr-3 font-medium text-slate-800">
                          {row.requirement}
                          <span className="ml-1 text-[10px] uppercase text-slate-400">{row.category}</span>
                        </td>
                        <td className="py-1.5 pr-3 text-slate-600">{row.profile_evidence ? "yes" : "—"}</td>
                        <td className="py-1.5 pr-3 text-slate-600">{row.resume_evidence ? "yes" : "—"}</td>
                        <td className="py-1.5">
                          <span className={`badge ${
                            row.status === "matched" ? "bg-emerald-50 text-emerald-700"
                              : row.status === "in_profile_not_resume" ? "bg-amber-50 text-amber-700"
                              : row.status === "in_resume_not_profile" ? "bg-sky-50 text-sky-700"
                              : "bg-red-50 text-red-700"}`}>
                            {row.status_label}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {table.quick_wins.length > 0 && (
                <p className="mt-3 text-xs text-amber-800">
                  Quick wins (already in your profile, missing from the resume):{" "}
                  {table.quick_wins.join(", ")}
                </p>
              )}
              <p className="mt-2 text-[11px] text-slate-500">{table.disclaimer}</p>
            </div>
          )}

          {plan && (
            <div className="card">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold">Gap-fix plan</h3>
                  <p className="mt-1 text-sm text-slate-600">
                    {plan.match_score}% overlap. Tick only the skills you can defend in an interview.
                  </p>
                </div>
                <button className="btn-primary" onClick={approvePlan} disabled={busy}>
                  {busy ? "Rebuilding…" : "Approve & rebuild resume"}
                </button>
              </div>

              <ul className="mt-3 space-y-2 text-sm">
                {plan.skills.filter((skill) => !skill.already_in_profile).map((skill) => (
                  <li key={skill.skill} className="flex items-start gap-2">
                    <input type="checkbox" className="mt-1" checked={selected.includes(skill.skill)}
                      onChange={() => toggleSkill(skill.skill)} />
                    <span>
                      <span className="font-medium text-slate-800">{skill.skill}</span>
                      <span className="ml-2 badge bg-slate-100 text-slate-600">{skill.source}</span>
                      <span className={`ml-2 text-xs ${skill.safe_to_claim ? "text-emerald-700" : "text-amber-700"}`}>
                        {skill.safe_to_claim ? `evidence: ${skill.evidence}` : "no evidence in your profile — add only if true"}
                      </span>
                    </span>
                  </li>
                ))}
                {plan.skills.filter((skill) => !skill.already_in_profile).length === 0 && (
                  <li className="text-slate-500">Your profile already covers every skill this posting asks for.</li>
                )}
              </ul>

              <p className="mt-3 text-xs text-slate-500">{plan.disclaimer}</p>

              {rebuilt && (
                <div className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
                  <p className="font-medium">
                    {rebuilt.added_skills.length} skill(s) added · profile v{rebuilt.profile_version}
                  </p>
                  {rebuilt.added_skills.length > 0 && (
                    <p className="text-xs">Added: {rebuilt.added_skills.join(", ")}</p>
                  )}
                  {rebuilt.skipped_skills.length > 0 && (
                    <p className="text-xs">Skipped: {rebuilt.skipped_skills.join(", ")}</p>
                  )}
                  {rebuilt.resume && (
                    <button className="btn-secondary mt-2"
                      onClick={() => downloadFile(`/resumes/${rebuilt.resume.id}/download?format=pdf`,
                                                  `resume_${rebuilt.resume.id}.pdf`)}>
                      Download updated resume (PDF)
                    </button>
                  )}
                </div>
              )}
            </div>
          )}

          {!analysis && !match && (
            <div className="card text-sm text-slate-600">
              Paste a posting on the left. You will get required skills, responsibilities, keywords and a
              transparent overlap analysis against your saved profile.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
