import { useState } from "react";
import { api } from "../services/api.js";
import { Alert, Field, PageHeader } from "../components/UI.jsx";

export default function JobAnalyzer() {
  const [form, setForm] = useState({ job_title: "", company: "", description: "" });
  const [analysis, setAnalysis] = useState(null);
  const [match, setMatch] = useState(null);
  const [busy, setBusy] = useState(false);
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
      const result = await api.matchJob({ description: form.description });
      setMatch(result);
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
          <Field label="Job description" hint="At least 30 characters.">
            <textarea className="input min-h-[220px]" required value={form.description} onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))} />
          </Field>
          <div className="flex gap-2">
            <button className="btn-primary flex-1" disabled={busy}>{busy ? "Analysing…" : "Analyse"}</button>
            <button type="button" className="btn-secondary" onClick={runMatch} disabled={busy || form.description.length < 30}>
              Match profile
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
