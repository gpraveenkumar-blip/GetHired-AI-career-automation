import { useEffect, useState } from "react";
import { api } from "../services/api.js";
import { useApi } from "../hooks/useApi.js";
import { Alert, Field, PageHeader, Spinner } from "../components/UI.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function Settings() {
  const { user, logout } = useAuth();
  const providers = useApi(() => api.listProviders());
  const settings = useApi(() => api.getSettings());
  const health = useApi(() => api.providerHealth());
  const [form, setForm] = useState({ default_provider_id: "", fallback_enabled: true });
  const [status, setStatus] = useState({ error: "", notice: "" });

  useEffect(() => {
    if (settings.data) {
      setForm({
        default_provider_id: settings.data.default_provider_id || "",
        fallback_enabled: settings.data.fallback_enabled,
      });
    }
  }, [settings.data]);

  async function save(event) {
    event.preventDefault();
    setStatus({ error: "", notice: "" });
    try {
      await api.updateSettings({
        default_provider_id: form.default_provider_id || null,
        fallback_enabled: form.fallback_enabled,
      });
      await settings.refresh();
      setStatus({ error: "", notice: "Settings saved." });
    } catch (err) {
      setStatus({ error: err.message, notice: "" });
    }
  }

  return (
    <div>
      <PageHeader title="Settings" description="Account details and AI defaults." />
      <Alert>{status.error}</Alert>
      <div className="mb-3"><Alert type="success">{status.notice}</Alert></div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card">
          <h3 className="font-semibold">Account</h3>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">Name</dt><dd>{user?.full_name || "—"}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Email</dt><dd>{user?.email}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Account type</dt>
              <dd>{user?.is_superuser ? "Administrator" : "Standard"}</dd></div>
          </dl>
          <button className="btn-secondary mt-4" onClick={logout}>Sign out</button>
        </div>

        <form onSubmit={save} className="card space-y-3">
          <h3 className="font-semibold">AI defaults</h3>
          <Field label="Default provider">
            <select className="input" value={form.default_provider_id}
              onChange={(event) => setForm((prev) => ({ ...prev, default_provider_id: event.target.value }))}>
              <option value="">No default (first enabled provider)</option>
              {(providers.data || []).map((provider) => (
                <option key={provider.id} value={provider.id}>{provider.name}</option>
              ))}
            </select>
          </Field>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={form.fallback_enabled}
              onChange={(event) => setForm((prev) => ({ ...prev, fallback_enabled: event.target.checked }))} />
            Enable fallback providers
          </label>
          <p className="text-xs text-slate-500">
            Fallback only applies to transient failures (timeouts, rate limits, upstream errors).
            Authentication failures are never retried elsewhere.
          </p>
          <button className="btn-primary">Save settings</button>
        </form>
      </div>

      <div className="mt-6 card">
        <h3 className="font-semibold">Provider health</h3>
        {health.loading ? <Spinner /> : (
          <ul className="mt-3 divide-y divide-slate-100 text-sm">
            {(health.data?.providers || []).map((provider) => (
              <li key={provider.id} className="flex items-center justify-between py-2">
                <span>{provider.name} <span className="text-xs text-slate-500">({provider.provider_key})</span></span>
                <span className={`badge ${
                  provider.status === "healthy" ? "bg-emerald-50 text-emerald-700"
                    : provider.status === "unhealthy" ? "bg-red-50 text-red-700"
                    : "bg-slate-100 text-slate-600"}`}>{provider.status}</span>
              </li>
            ))}
            {!health.data?.providers?.length && <li className="py-2 text-slate-500">No providers yet.</li>}
          </ul>
        )}
      </div>
    </div>
  );
}
