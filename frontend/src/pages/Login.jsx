import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { Alert, Field } from "../components/UI.jsx";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-navy-900 p-12 text-white lg:flex">
        <div className="flex items-center gap-2">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-brand-500 to-violet-600">
            <Sparkles className="h-5 w-5" aria-hidden />
          </span>
          <span className="text-lg font-semibold">GetHired</span>
        </div>
        <div>
          <h1 className="max-w-md text-3xl font-semibold leading-tight">
            One profile. Three career assets. Better opportunities.
          </h1>
          <p className="mt-4 max-w-md text-sm text-slate-300">
            Generate ATS-ready resumes, tailored cover letters and portfolio sites with any AI
            provider you choose — cloud, local or your own endpoint.
          </p>
        </div>
        <p className="text-xs text-slate-500">Backend-first. Provider-independent. Your keys stay encrypted.</p>
      </div>

      <div className="flex items-center justify-center p-6">
        <form onSubmit={onSubmit} className="w-full max-w-sm space-y-4">
          <div>
            <h2 className="text-2xl font-semibold">Sign in</h2>
            <p className="mt-1 text-sm text-slate-600">Use the account you registered with.</p>
          </div>
          <Alert>{error}</Alert>
          <Field label="Email">
            <input className="input" type="email" required value={email}
              onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          </Field>
          <Field label="Password">
            <input className="input" type="password" required value={password}
              onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
          </Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
          <p className="text-center text-sm text-slate-600">
            New here? <Link className="font-medium text-brand-600" to="/register">Create an account</Link>
          </p>
        </form>
      </div>
    </div>
  );
}
