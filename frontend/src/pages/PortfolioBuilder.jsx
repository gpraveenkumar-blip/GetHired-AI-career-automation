import { useState } from "react";
import { Download, Trash2 } from "lucide-react";
import { api, downloadFile } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, EmptyState, Field, PageHeader, Spinner } from "../components/UI.jsx";

export default function PortfolioBuilder() {
  const portfolios = useApi(() => api.listPortfolios());
  const [form, setForm] = useState({ template: "minimal", title: "", tone: "professional" });
  const [result, setResult] = useState(null);
  const [html, setHtml] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function generate(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api.generatePortfolio({
        template: form.template,
        title: form.title || undefined,
        tone: form.tone,
      });
      setResult(created);
      setHtml(await api.previewPortfolio(created.id));
      await portfolios.refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function preview(item) {
    setResult(item);
    try {
      setHtml(await api.previewPortfolio(item.id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(id) {
    if (!window.confirm("Delete this portfolio?")) return;
    try {
      await api.deletePortfolio(id);
      if (result?.id === id) {
        setResult(null);
        setHtml("");
      }
      await portfolios.refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <PageHeader title="Portfolio Builder"
        description="Your projects and experience rendered through a trusted template — no model-generated code ever runs." />
      <Alert>{error}</Alert>

      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={generate} className="card space-y-3 lg:col-span-2">
          <Field label="Template">
            <select className="input" value={form.template} onChange={(e) => setForm((prev) => ({ ...prev, template: e.target.value }))}>
              <option value="minimal">Minimal</option>
              <option value="modern">Modern</option>
              <option value="editorial">Editorial</option>
            </select>
          </Field>
          <Field label="Site title (optional)">
            <input className="input" value={form.title} onChange={(e) => setForm((prev) => ({ ...prev, title: e.target.value }))} />
          </Field>
          <Field label="Tone">
            <select className="input" value={form.tone} onChange={(e) => setForm((prev) => ({ ...prev, tone: e.target.value }))}>
              <option value="professional">Professional</option>
              <option value="conversational">Conversational</option>
            </select>
          </Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Building…" : "Generate portfolio"}</button>
          <p className="text-xs text-slate-500">The ZIP contains a single self-contained index.html you can host anywhere.</p>
        </form>

        <div className="lg:col-span-3">
          {!result ? (
            <EmptyState title="No portfolio selected" description="Generate one, or preview a saved portfolio below." />
          ) : (
            <div className="card">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-semibold">{result.title}</h3>
                  <p className="text-xs text-slate-500">{result.template} template</p>
                </div>
                <button className="btn-secondary" onClick={() => downloadFile(`/portfolios/${result.id}/download`, `portfolio_${result.id}.zip`)}>
                  <Download className="h-4 w-4" /> Download ZIP
                </button>
              </div>
              <iframe title="Portfolio preview" sandbox="" srcDoc={html}
                className="h-[520px] w-full rounded-lg border border-slate-200 bg-white" />
            </div>
          )}

          <div className="mt-6">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">Saved portfolios</h3>
            {portfolios.loading ? <Spinner /> : !portfolios.data?.items?.length ? (
              <p className="text-sm text-slate-500">Nothing saved yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
                {portfolios.data.items.map((item) => (
                  <li key={item.id} className="flex items-center justify-between gap-2 px-4 py-3 text-sm">
                    <button className="text-left" onClick={() => preview(item)}>
                      <span className="font-medium text-slate-800">{item.title}</span>
                      <span className="block text-xs text-slate-500">{item.template} · {new Date(item.created_at).toLocaleString()}</span>
                    </button>
                    <button className="btn-danger" onClick={() => remove(item.id)} aria-label="Delete portfolio"><Trash2 className="h-4 w-4" /></button>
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
