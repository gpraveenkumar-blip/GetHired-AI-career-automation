import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "../services/api.js";
import { Alert, Field, PageHeader, Spinner } from "../components/UI.jsx";
import FileDropzone from "../components/FileDropzone.jsx";

const EMPTY = {
  full_name: "", email: "", phone: "", location: "", linkedin: "", github: "", portfolio_url: "",
  headline: "", summary: "", career_objective: "", technical_skills: [], soft_skills: [], achievements: [],
  workshops_presentations: [], extracurricular: [], target_roles: [],
  experience_level: "experienced", education: [], experiences: [], projects: [], certifications: [],
};

const STEPS = ["Personal", "Skills", "Experience", "Education & projects"];

function csv(value) {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

export default function CareerProfile() {
  const [form, setForm] = useState(EMPTY);
  const [existingId, setExistingId] = useState(null);
  const [step, setStep] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [extraction, setExtraction] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const profile = await api.getProfile();
        setForm({ ...EMPTY, ...profile });
        setExistingId(profile.id);
      } catch (err) {
        if (err.status !== 404) setError(err.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  function set(key, value) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function updateList(key, index, field, value) {
    setForm((prev) => {
      const list = [...(prev[key] || [])];
      list[index] = { ...list[index], [field]: value };
      return { ...prev, [key]: list };
    });
  }

  function addItem(key, template) {
    setForm((prev) => ({ ...prev, [key]: [...(prev[key] || []), { ...template }] }));
  }

  function removeItem(key, index) {
    setForm((prev) => ({ ...prev, [key]: prev[key].filter((_, i) => i !== index) }));
  }

  async function save(event) {
    event?.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const payload = { ...form };
      delete payload.id;
      delete payload.user_id;
      delete payload.version;
      delete payload.is_current;
      delete payload.created_at;
      delete payload.updated_at;
      const saved = existingId ? await api.updateProfile(payload) : await api.createProfile(payload);
      setExistingId(saved.id);
      setForm({ ...EMPTY, ...saved });
      setNotice(`Profile saved as version ${saved.version}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function uploadResume(file) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.uploadResume(file);
      setExtraction(result.document?.id ? await api.uploadStatus(result.document.id) : null);
      setNotice(result.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function importExtraction() {
    setBusy(true);
    setError("");
    try {
      const payload = { ...(extraction?.extraction || {}) };
      delete payload._meta;
      delete payload.confidence;
      const saved = await api.importExtraction(payload);
      setForm({ ...EMPTY, ...saved });
      setExistingId(saved.id);
      setExtraction(null);
      setNotice(`Imported into your profile (version ${saved.version}). Review each field before generating.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <Spinner label="Loading profile" />;

  return (
    <div>
      <PageHeader title="Career Profile"
        description="One verified profile powers every resume, cover letter and portfolio."
        actions={<button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>} />
      <Alert>{error}</Alert>
      <div className="mb-3"><Alert type="success">{notice}</Alert></div>

      <div className="mb-6 grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <div className="card">
            <h3 className="mb-2 font-semibold">Import from an existing resume</h3>
            <p className="mb-3 text-sm text-slate-600">
              Extraction is deterministic plus AI-assisted, and nothing enters your profile until you confirm it.
            </p>
            <FileDropzone label="Drop your resume" busy={busy} onFile={uploadResume} />
          </div>
        </div>
        <div className="card">
          <h3 className="font-semibold">Extraction preview</h3>
          {!extraction ? (
            <p className="mt-2 text-sm text-slate-500">Upload a resume to see what was detected.</p>
          ) : (
            <div className="mt-2 space-y-1 text-sm">
              <p><span className="text-slate-500">Name:</span> {extraction.extraction?.full_name || "—"}</p>
              <p><span className="text-slate-500">Email:</span> {extraction.extraction?.email || "—"}</p>
              <p><span className="text-slate-500">Skills:</span> {(extraction.extraction?.technical_skills || []).length}</p>
              <p><span className="text-slate-500">Roles:</span> {(extraction.extraction?.experiences || []).length}</p>
              <p><span className="text-slate-500">Projects:</span> {(extraction.extraction?.projects || []).length}</p>
              <p><span className="text-slate-500">Confidence:</span> {Math.round((extraction.extraction_confidence || 0) * 100)}%</p>
              <button className="btn-primary mt-2 w-full" onClick={importExtraction} disabled={busy}>
                Confirm &amp; import
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="mb-4 flex flex-wrap gap-2">
        {STEPS.map((label, index) => (
          <button key={label} onClick={() => setStep(index)}
            className={`rounded-full px-3 py-1.5 text-sm ${step === index ? "bg-brand-600 text-white" : "bg-white text-slate-600 border border-slate-200"}`}>
            {index + 1}. {label}
          </button>
        ))}
      </div>

      <form onSubmit={save} className="card space-y-4">
        {step === 0 && (
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="Full name"><input className="input" value={form.full_name || ""} onChange={(e) => set("full_name", e.target.value)} /></Field>
            <Field label="Email"><input className="input" type="email" value={form.email || ""} onChange={(e) => set("email", e.target.value)} /></Field>
            <Field label="Phone"><input className="input" value={form.phone || ""} onChange={(e) => set("phone", e.target.value)} /></Field>
            <Field label="Location"><input className="input" value={form.location || ""} onChange={(e) => set("location", e.target.value)} /></Field>
            <Field label="LinkedIn"><input className="input" value={form.linkedin || ""} onChange={(e) => set("linkedin", e.target.value)} /></Field>
            <Field label="GitHub"><input className="input" value={form.github || ""} onChange={(e) => set("github", e.target.value)} /></Field>
            <Field label="Portfolio URL"><input className="input" value={form.portfolio_url || ""} onChange={(e) => set("portfolio_url", e.target.value)} /></Field>
            <Field label="Professional headline"><input className="input" value={form.headline || ""} onChange={(e) => set("headline", e.target.value)} /></Field>
            <Field label="Experience level">
              <select className="input" value={form.experience_level || "experienced"} onChange={(e) => set("experience_level", e.target.value)}>
                <option value="fresher">Fresher</option>
                <option value="experienced">Experienced</option>
              </select>
            </Field>
            <div className="md:col-span-2">
              <Field label="Career objective (optional, especially for freshers)">
                <textarea className="input min-h-[75px]" value={form.career_objective || ""} onChange={(e) => set("career_objective", e.target.value)} />
              </Field>
            </div>
            <div className="md:col-span-2">
              <Field label="Professional summary">
                <textarea className="input min-h-[100px]" value={form.summary || ""} onChange={(e) => set("summary", e.target.value)} />
              </Field>
            </div>
            <div className="md:col-span-2">
              <Field label="Target roles" hint="Comma separated.">
                <input className="input" value={(form.target_roles || []).join(", ")} onChange={(e) => set("target_roles", csv(e.target.value))} />
              </Field>
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="grid gap-4">
            <Field label="Technical skills" hint="Comma separated. Only list what you can defend in an interview.">
              <textarea className="input min-h-[80px]" value={(form.technical_skills || []).join(", ")} onChange={(e) => set("technical_skills", csv(e.target.value))} />
            </Field>
            <Field label="Soft skills">
              <input className="input" value={(form.soft_skills || []).join(", ")} onChange={(e) => set("soft_skills", csv(e.target.value))} />
            </Field>
            <Field label="Achievements" hint="One per line — academic awards, certifications highlights and competition results.">
              <textarea className="input min-h-[80px]" value={(form.achievements || []).join("\n")}
                onChange={(e) => set("achievements", e.target.value.split("\n").map((s) => s.trim()).filter(Boolean))} />
            </Field>
            <Field label="Workshops and presentations" hint="One per line — workshops, paper presentations, poster presentations and project exhibitions.">
              <textarea className="input min-h-[80px]" value={(form.workshops_presentations || []).join("\n")}
                onChange={(e) => set("workshops_presentations", e.target.value.split("\n").map((s) => s.trim()).filter(Boolean))} />
            </Field>
            <Field label="Extracurricular activities"
              hint="One per line — sports, cultural events, volunteering, hosting. Appears as its own resume section.">
              <textarea className="input min-h-[80px]" value={(form.extracurricular || []).join("\n")}
                onChange={(e) => set("extracurricular", e.target.value.split("\n").map((s) => s.trim()).filter(Boolean))} />
            </Field>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            {(form.experiences || []).map((item, index) => (
              <div key={index} className="rounded-lg border border-slate-200 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <p className="text-sm font-medium">Role {index + 1}</p>
                  <button type="button" className="btn-danger" onClick={() => removeItem("experiences", index)}><Trash2 className="h-4 w-4" /></button>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  <Field label="Job title"><input className="input" value={item.title || ""} onChange={(e) => updateList("experiences", index, "title", e.target.value)} /></Field>
                  <Field label="Company"><input className="input" value={item.company || ""} onChange={(e) => updateList("experiences", index, "company", e.target.value)} /></Field>
                  <Field label="Start"><input className="input" value={item.start_date || ""} onChange={(e) => updateList("experiences", index, "start_date", e.target.value)} /></Field>
                  <Field label="End"><input className="input" value={item.end_date || ""} onChange={(e) => updateList("experiences", index, "end_date", e.target.value)} /></Field>
                  <Field label="Location"><input className="input" value={item.location || ""} onChange={(e) => updateList("experiences", index, "location", e.target.value)} /></Field>
                  <Field label="Currently working here">
                    <input type="checkbox" checked={Boolean(item.is_current)} onChange={(e) => updateList("experiences", index, "is_current", e.target.checked)} />
                  </Field>
                  <Field label="Type">
                    <select className="input" value={item.kind || "work"} onChange={(e) => updateList("experiences", index, "kind", e.target.value)}>
                      <option value="work">Full-time / work</option>
                      <option value="internship">Internship (unspecified)</option>
                      <option value="paid_internship">Paid internship</option>
                      <option value="unpaid_internship">Unpaid internship</option>
                      <option value="ppo_internship">PPO / pre-placement internship</option>
                      <option value="training">Training / structured learning</option>
                      <option value="project_based">Project-based / live project</option>
                    </select>
                  </Field>
                  <Field label="Technologies" hint="Comma separated.">
                    <input className="input" value={(item.technologies || []).join(", ")}
                      onChange={(e) => updateList("experiences", index, "technologies", csv(e.target.value))} />
                  </Field>
                  <div className="md:col-span-2">
                    <Field label="Description / responsibilities">
                      <textarea className="input min-h-[70px]" value={item.description || ""} onChange={(e) => updateList("experiences", index, "description", e.target.value)} />
                    </Field>
                  </div>
                  <div className="md:col-span-2">
                    <Field label="Highlights" hint="One achievement per line. Include real metrics only.">
                      <textarea className="input min-h-[80px]" value={(item.highlights || []).join("\n")}
                        onChange={(e) => updateList("experiences", index, "highlights", e.target.value.split("\n").map((s) => s.trim()).filter(Boolean))} />
                    </Field>
                  </div>
                </div>
              </div>
            ))}
            <button type="button" className="btn-secondary"
              onClick={() => addItem("experiences", { kind: "work", company: "", title: "", highlights: [], technologies: [] })}>
              <Plus className="h-4 w-4" /> Add role
            </button>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-6">
            <div>
              <h4 className="mb-2 text-sm font-semibold text-slate-800">Education</h4>
              <div className="space-y-3">
                {(form.education || []).map((item, index) => (
                  <div key={index} className="rounded-lg border border-slate-200 p-4">
                    <div className="grid gap-3 md:grid-cols-2">
                      <Field label="Institution"><input className="input" value={item.institution || ""} onChange={(e) => updateList("education", index, "institution", e.target.value)} /></Field>
                      <Field label="Degree"><input className="input" value={item.degree || ""} onChange={(e) => updateList("education", index, "degree", e.target.value)} /></Field>
                      <Field label="Field of study"><input className="input" value={item.field_of_study || ""} onChange={(e) => updateList("education", index, "field_of_study", e.target.value)} /></Field>
                      <Field label="Start"><input className="input" value={item.start_date || ""} onChange={(e) => updateList("education", index, "start_date", e.target.value)} /></Field>
                      <Field label="End"><input className="input" value={item.end_date || ""} onChange={(e) => updateList("education", index, "end_date", e.target.value)} /></Field>
                      <Field label="Grade"><input className="input" value={item.grade || ""} onChange={(e) => updateList("education", index, "grade", e.target.value)} /></Field>
                      <Field label="Location"><input className="input" value={item.location || ""} onChange={(e) => updateList("education", index, "location", e.target.value)} /></Field>
                    </div>
                    <button type="button" className="btn-danger mt-3" onClick={() => removeItem("education", index)}><Trash2 className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
              <button type="button" className="btn-secondary mt-3" onClick={() => addItem("education", { institution: "", degree: "" })}>
                <Plus className="h-4 w-4" /> Add education
              </button>
            </div>

            <div>
              <h4 className="mb-2 text-sm font-semibold text-slate-800">Projects</h4>
              <div className="space-y-3">
                {(form.projects || []).map((item, index) => (
                  <div key={index} className="rounded-lg border border-slate-200 p-4">
                    <div className="grid gap-3 md:grid-cols-2">
                      <Field label="Name"><input className="input" value={item.name || ""} onChange={(e) => updateList("projects", index, "name", e.target.value)} /></Field>
                      <Field label="Your role (individual / team contribution)"><input className="input" value={item.role || ""} onChange={(e) => updateList("projects", index, "role", e.target.value)} /></Field>
                      <Field label="Start date"><input className="input" value={item.start_date || ""} onChange={(e) => updateList("projects", index, "start_date", e.target.value)} /></Field>
                      <Field label="End date"><input className="input" value={item.end_date || ""} onChange={(e) => updateList("projects", index, "end_date", e.target.value)} /></Field>
                      <Field label="Link"><input className="input" value={item.link || ""} onChange={(e) => updateList("projects", index, "link", e.target.value)} /></Field>
                      <div className="md:col-span-2">
                        <Field label="Description"><textarea className="input" value={item.description || ""} onChange={(e) => updateList("projects", index, "description", e.target.value)} /></Field>
                      </div>
                      <Field label="Technologies" hint="Comma separated.">
                        <input className="input" value={(item.technologies || []).join(", ")}
                          onChange={(e) => updateList("projects", index, "technologies", csv(e.target.value))} />
                      </Field>
                      <Field label="Highlights" hint="One per line.">
                        <textarea className="input" value={(item.highlights || []).join("\n")}
                          onChange={(e) => updateList("projects", index, "highlights", e.target.value.split("\n").map((s) => s.trim()).filter(Boolean))} />
                      </Field>
                    </div>
                    <button type="button" className="btn-danger mt-3" onClick={() => removeItem("projects", index)}><Trash2 className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
              <button type="button" className="btn-secondary mt-3" onClick={() => addItem("projects", { name: "", technologies: [], highlights: [] })}>
                <Plus className="h-4 w-4" /> Add project
              </button>
            </div>

            <div>
              <h4 className="mb-2 text-sm font-semibold text-slate-800">Certifications</h4>
              <div className="space-y-3">
                {(form.certifications || []).map((item, index) => (
                  <div key={index} className="flex flex-wrap items-end gap-2">
                    <div className="min-w-[200px] flex-1"><Field label="Name"><input className="input" value={item.name || ""} onChange={(e) => updateList("certifications", index, "name", e.target.value)} /></Field></div>
                    <div className="min-w-[160px] flex-1"><Field label="Issuer"><input className="input" value={item.issuer || ""} onChange={(e) => updateList("certifications", index, "issuer", e.target.value)} /></Field></div>
                    <div className="w-32"><Field label="Date"><input className="input" value={item.issue_date || ""} onChange={(e) => updateList("certifications", index, "issue_date", e.target.value)} /></Field></div>
                    <button type="button" className="btn-danger" onClick={() => removeItem("certifications", index)}><Trash2 className="h-4 w-4" /></button>
                  </div>
                ))}
              </div>
              <button type="button" className="btn-secondary mt-3" onClick={() => addItem("certifications", { name: "" })}>
                <Plus className="h-4 w-4" /> Add certification
              </button>
            </div>
          </div>
        )}

        <div className="flex justify-between border-t border-slate-100 pt-4">
          <button type="button" className="btn-secondary" disabled={step === 0} onClick={() => setStep((s) => s - 1)}>Back</button>
          {step < STEPS.length - 1 ? (
            <button type="button" className="btn-primary" onClick={() => setStep((s) => s + 1)}>Next</button>
          ) : (
            <button className="btn-primary" disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>
          )}
        </div>
      </form>
    </div>
  );
}
