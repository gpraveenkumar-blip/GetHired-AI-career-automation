import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, KeyRound, Plus, RefreshCw, Trash2, XCircle, Zap } from "lucide-react";
import { api } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, EmptyState, Field, PageHeader, Spinner } from "../components/UI.jsx";

const TASKS = [
  ["resume", "Resume generation"],
  ["cover_letter", "Cover letter"],
  ["portfolio", "Portfolio"],
  ["job_analysis", "Job analysis"],
  ["extraction", "Resume extraction"],
];

export default function ProviderSettings() {
  const catalog = useApi(() => api.catalog());
  const providers = useApi(() => api.listProviders());
  const settings = useApi(() => api.getSettings());
  const freeModels = useApi(() => api.getFreeModels());
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ provider_key: "openai", name: "", base_url: "", api_key: "" });
  const [models, setModels] = useState({});
  const [keyDrafts, setKeyDrafts] = useState({});

  const selectedSpec = useMemo(
    () => catalog.data?.find((entry) => entry.key === form.provider_key),
    [catalog.data, form.provider_key]
  );

  useEffect(() => {
    if (selectedSpec) {
      setForm((prev) => ({ ...prev, base_url: selectedSpec.default_base_url || "", name: prev.name || "" }));
    }
  }, [selectedSpec]);

  async function run(action, successMessage) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      if (successMessage) setNotice(successMessage);
      await providers.refresh();
      await settings.refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function addProvider(event) {
    event.preventDefault();
    const payload = {
      provider_key: form.provider_key,
      name: form.name || undefined,
      base_url: form.base_url || undefined,
      api_key: form.api_key || undefined,
    };
    await run(async () => {
      const created = await api.createProvider(payload);
      setForm((prev) => ({ ...prev, name: "", api_key: "" }));
      const loaded = await api.providerModels(created.id, true).catch(() => []);
      setModels((prev) => ({ ...prev, [created.id]: loaded }));
    }, "Provider added and models discovered.");
  }

  async function testProvider(id) {
    setBusy(true);
    setError("");
    try {
      const result = await api.testProvider(id);
      setNotice(result.ok ? `Connected — ${result.message} (${result.latency_ms} ms)` : `Failed — ${result.message}`);
      await providers.refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function loadModels(id) {
    setBusy(true);
    try {
      const loaded = await api.providerModels(id, true);
      setModels((prev) => ({ ...prev, [id]: loaded }));
      setNotice(`${loaded.length} models available.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function setRoute(task, providerId, model) {
    await run(() => api.setRoute(task, { provider_id: providerId || null, model: model || null, fallbacks: [] }),
      `Routing for ${task.replace("_", " ")} updated.`);
  }

  const providerOptions = providers.data || [];

  return (
    <div>
      <PageHeader title="AI Provider Settings"
        description="Bring your own key or point GetHired at a local model. Keys are encrypted at rest and never returned to the browser." />
      <Alert>{error}</Alert>
      <div className="mb-3"><Alert type="success">{notice}</Alert></div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={addProvider} className="card space-y-3 lg:col-span-1">
          <h3 className="flex items-center gap-2 font-semibold"><Plus className="h-4 w-4" /> Add a provider</h3>
          <Field label="Provider">
            <select className="input" value={form.provider_key}
              onChange={(event) => setForm((prev) => ({ ...prev, provider_key: event.target.value, api_key: "" }))}>
              {(catalog.data || []).map((entry) => (
                <option key={entry.key} value={entry.key}>{entry.label} · {entry.category}</option>
              ))}
            </select>
          </Field>
          {selectedSpec && <p className="text-xs text-slate-500">{selectedSpec.description}</p>}
          <Field label="Display name" hint="Used to tell multiple keys apart.">
            <input className="input" value={form.name} placeholder={selectedSpec?.label}
              onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))} />
          </Field>
          <Field label="Base URL" hint={selectedSpec?.is_local
            ? "Localhost means the machine running the backend, not your laptop."
            : "Leave the default unless you use a proxy or gateway."}>
            <input className="input" value={form.base_url}
              onChange={(event) => setForm((prev) => ({ ...prev, base_url: event.target.value }))} />
          </Field>
          <Field label={selectedSpec?.requires_api_key ? "API key" : "API key (optional)"}>
            <input className="input" type="password" value={form.api_key} autoComplete="off"
              onChange={(event) => setForm((prev) => ({ ...prev, api_key: event.target.value }))} />
          </Field>
          <button className="btn-primary w-full" disabled={busy}>Add provider</button>
        </form>

        <div className="space-y-4 lg:col-span-2">
          {providers.loading ? (
            <Spinner />
          ) : !providerOptions.length ? (
            <EmptyState title="No providers configured" description="Add one on the left to start generating." />
          ) : (
            providerOptions.map((provider) => (
              <div key={provider.id} className="card">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-slate-900">
                      {provider.name}
                      {provider.is_default && <span className="badge ml-2 bg-brand-50 text-brand-700">default</span>}
                    </h3>
                    <p className="text-xs text-slate-500">{provider.provider_key} · {provider.base_url}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      Key: {provider.api_key_hint || "not set"}
                      {provider.last_test_ok === true && <span className="ml-2 text-emerald-600">verified</span>}
                      {provider.last_test_ok === false && <span className="ml-2 text-red-600">failed</span>}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button className="btn-secondary" onClick={() => testProvider(provider.id)} disabled={busy}>
                      <Zap className="h-4 w-4" /> Test
                    </button>
                    <button className="btn-secondary" onClick={() => loadModels(provider.id)} disabled={busy}>
                      <RefreshCw className="h-4 w-4" /> Models
                    </button>
                    <button className="btn-danger" disabled={busy}
                      onClick={() => window.confirm(`Delete ${provider.name}?`) && run(() => api.deleteProvider(provider.id), "Provider deleted.")}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap items-end gap-2">
                  <div className="min-w-[220px] flex-1">
                    <Field label="Replace API key">
                      <input className="input" type="password" placeholder="New key" autoComplete="off"
                        value={keyDrafts[provider.id] || ""}
                        onChange={(event) => setKeyDrafts((prev) => ({ ...prev, [provider.id]: event.target.value }))} />
                    </Field>
                  </div>
                  <button className="btn-secondary" disabled={busy || !keyDrafts[provider.id]}
                    onClick={() => run(async () => {
                      await api.replaceKey(provider.id, keyDrafts[provider.id]);
                      setKeyDrafts((prev) => ({ ...prev, [provider.id]: "" }));
                    }, "API key replaced.")}>
                    <KeyRound className="h-4 w-4" /> Save key
                  </button>
                  <label className="flex items-center gap-2 text-sm text-slate-600">
                    <input type="checkbox" checked={provider.is_enabled}
                      onChange={(event) => run(() => api.updateProvider(provider.id, { is_enabled: event.target.checked }))} />
                    Enabled
                  </label>
                </div>

                {models[provider.id]?.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {models[provider.id].slice(0, 12).map((model) => (
                      <span key={model.id} className="badge bg-slate-100 text-slate-700">{model.model_id}</span>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>

      <div className="mt-6 card">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 className="font-semibold">Free-only chain</h3>
            <p className="mt-1 max-w-xl text-sm text-slate-600">
              Driven by <code className="rounded bg-slate-100 px-1">FREE_MODEL_CHAIN</code>. Apply it to
              provision the providers and route every task down the chain in order.
            </p>
          </div>
          <button className="btn-primary" disabled={busy}
            onClick={() => run(async () => {
              await api.applyFreeModels();
              await freeModels.refresh();
            }, "Free chain applied to every task.")}>
            Apply free chain
          </button>
        </div>
        {freeModels.loading ? <Spinner /> : (
          <ol className="mt-4 space-y-2 text-sm">
            {(freeModels.data?.chain || []).map((slot) => (
              <li key={`${slot.provider_key}-${slot.model}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2">
                <span>
                  <span className="font-medium">{slot.priority + 1}. {slot.provider_label}</span>
                  <span className="ml-2 text-xs text-slate-500">{slot.model}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span className="badge bg-slate-100 text-slate-600">{slot.quota_mode}</span>
                  <span className={`badge ${slot.configured ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                    {slot.configured ? "ready" : "needs key"}
                  </span>
                </span>
              </li>
            ))}
          </ol>
        )}
        {freeModels.error && <Alert>{freeModels.error}</Alert>}
      </div>

      <div className="mt-6 card">
        <h3 className="font-semibold">Task routing</h3>
        <p className="mt-1 text-sm text-slate-600">
          Assign a different provider or model to each task. Leave a task empty to use the default provider.
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {TASKS.map(([task, label]) => {
            const route = settings.data?.task_routes?.[task] || {};
            const providerModels = models[route.provider_id] || [];
            return (
              <div key={task} className="rounded-lg border border-slate-200 p-3">
                <p className="mb-2 text-sm font-medium text-slate-800">{label}</p>
                <select className="input mb-2" value={route.provider_id || ""}
                  onChange={(event) => setRoute(task, event.target.value, "")}>
                  <option value="">Use default provider</option>
                  {providerOptions.map((provider) => (
                    <option key={provider.id} value={provider.id}>{provider.name}</option>
                  ))}
                </select>
                <input className="input" placeholder="Model (optional)" defaultValue={route.model || ""}
                  onBlur={(event) => route.provider_id && setRoute(task, route.provider_id, event.target.value)} />
                {providerModels.length > 0 && (
                  <p className="mt-1 text-xs text-slate-500">
                    Available: {providerModels.slice(0, 4).map((m) => m.model_id).join(", ")}
                  </p>
                )}
              </div>
            );
          })}
        </div>
        <label className="mt-4 flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={Boolean(settings.data?.fallback_enabled)}
            onChange={(event) => run(() => api.updateSettings({ fallback_enabled: event.target.checked }))} />
          Allow fallback to another provider when the primary fails with a transient error
        </label>
      </div>
    </div>
  );
}
