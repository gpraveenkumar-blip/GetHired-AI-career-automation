import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { Alert, Field } from "../components/UI.jsx";

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function update(key) {
    return (event) => setForm((prev) => ({ ...prev, [key]: event.target.value }));
  }

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await register(form);
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <form onSubmit={onSubmit} className="card w-full max-w-md space-y-4">
        <div>
          <h1 className="text-2xl font-semibold">Create your GetHired account</h1>
          <p className="mt-1 text-sm text-slate-600">Then add an AI provider to start generating.</p>
        </div>
        <Alert>{error}</Alert>
        <Field label="Full name">
          <input className="input" value={form.full_name} onChange={update("full_name")} />
        </Field>
        <Field label="Email">
          <input className="input" type="email" required value={form.email} onChange={update("email")} />
        </Field>
        <Field label="Password" hint="At least 8 characters.">
          <input className="input" type="password" required minLength={8} value={form.password}
            onChange={update("password")} autoComplete="new-password" />
        </Field>
        <button className="btn-primary w-full" disabled={busy}>
          {busy ? "Creating account…" : "Create account"}
        </button>
        <p className="text-center text-sm text-slate-600">
          Already registered? <Link className="font-medium text-brand-600" to="/login">Sign in</Link>
        </p>
      </form>
    </div>
  );
}
