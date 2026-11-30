import { Link } from "react-router-dom";
import { ArrowRight, Cpu, FileText, FolderOpen, Globe, Mail, User } from "lucide-react";
import { api } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { PageHeader, Spinner, Alert } from "../components/UI.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function Dashboard() {
  const { user } = useAuth();
  const profile = useApi(() => api.getProfile());
  const providers = useApi(() => api.listProviders());
  const resumes = useApi(() => api.listResumes());
  const letters = useApi(() => api.listCoverLetters());
  const portfolios = useApi(() => api.listPortfolios());
  const health = useApi(() => api.health());

  const stats = [
    { label: "Profile", value: profile.data ? `v${profile.data.version}` : "Not created", icon: User, to: "/profile" },
    { label: "AI providers", value: providers.data?.length ?? 0, icon: Cpu, to: "/providers" },
    { label: "Resumes", value: resumes.data?.total ?? 0, icon: FileText, to: "/resume" },
    { label: "Cover letters", value: letters.data?.total ?? 0, icon: Mail, to: "/cover-letter" },
    { label: "Portfolios", value: portfolios.data?.total ?? 0, icon: Globe, to: "/portfolio" },
  ];

  const actions = [
    { title: "Import your resume", text: "Upload a PDF or DOCX and confirm the extracted fields.", to: "/profile", cta: "Open profile" },
    { title: "Connect an AI provider", text: "OpenAI, Gemini, Groq, Ollama — or any custom endpoint.", to: "/providers", cta: "Add provider" },
    { title: "Learn ATS resume writing", text: "Follow the resume-writing guide based on your classroom notes.", to: "/resume-guide", cta: "Open guide" },
  { title: "Tailor a resume", text: "Paste a job description and review a matched version before saving.", to: "/resume", cta: "Build resume" },
    { title: "Analyse a job", text: "See required skills, gaps and transparent match scoring.", to: "/jobs", cta: "Analyse job" },
  ];

  return (
    <div>
      <PageHeader
        title={`Welcome${user?.full_name ? `, ${user.full_name.split(" ")[0]}` : ""}`}
        description="Your career workspace: one profile, three assets, every provider."
      />
      {health.error && <Alert>{health.error}</Alert>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {stats.map(({ label, value, icon: Icon, to }) => (
          <Link key={label} to={to} className="card hover:border-brand-300">
            <div className="flex items-center justify-between">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
              <Icon className="h-4 w-4 text-brand-600" aria-hidden />
            </div>
            <p className="mt-2 text-2xl font-semibold text-slate-900">{value}</p>
          </Link>
        ))}
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        {actions.map(({ title, text, to, cta }) => (
          <div key={title} className="card flex flex-col justify-between">
            <div>
              <h3 className="font-semibold text-slate-900">{title}</h3>
              <p className="mt-1 text-sm text-slate-600">{text}</p>
            </div>
            <Link to={to} className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-brand-600">
              {cta} <ArrowRight className="h-4 w-4" aria-hidden />
            </Link>
          </div>
        ))}
      </div>

      <div className="mt-6 card">
        <h3 className="font-semibold text-slate-900">System status</h3>
        {health.loading ? (
          <Spinner />
        ) : (
          <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
            <div><dt className="text-slate-500">API</dt><dd className="font-medium">{health.data?.status ?? "unknown"}</dd></div>
            <div><dt className="text-slate-500">Database</dt><dd className="font-medium">{health.data?.database ?? "unknown"}</dd></div>
            <div><dt className="text-slate-500">Task mode</dt><dd className="font-medium">{health.data?.task_mode ?? "—"}</dd></div>
          </dl>
        )}
      </div>
    </div>
  );
}
