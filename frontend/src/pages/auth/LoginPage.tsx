import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { apiErrorMessage } from "../../services/api";
import { ROLE_HOME } from "../../utils/roleHome";
import { takePage } from "../../utils/returnTo";
import { Field } from "../../components/ui";
import { AuthShell } from "./AuthShell";

const DEMO_ACCOUNTS = [
  { label: "Citizen", email: "citizen@civicai.demo" },
  { label: "Officer", email: "roads.officer@civicai.demo" },
  { label: "Department head", email: "roads.head@civicai.demo" },
  { label: "Administrator", email: "admin@civicai.demo" },
];

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();
  const ended = useSearchParams()[0].has("ended");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true); setError("");
    try {
      const user = await login(email, password);
      navigate(takePage(user.id) ?? ROLE_HOME[user.role], { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell title="Sign in" description="Follow your complaints or manage your department's work.">
      <form onSubmit={submit} className="space-y-5">
        {ended && !error && <output className="block rounded-xl border border-line bg-raised px-4 py-3 text-sm">Your session has ended. Sign in again to continue.</output>}
        {error && <p role="alert" className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">{error}</p>}
        <Field label="Email"><input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password"><input className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <button className="btn-primary w-full" disabled={loading} type="submit">{loading ? "Signing in…" : "Sign in"}</button>
      </form>
      <p className="mt-6 text-sm"><Link to="/forgot-password" className="link">Forgot your password?</Link></p>
      <p className="mt-3 text-sm text-muted">New here? <Link to="/register" className="link">Create a citizen account</Link></p>
      <details className="mt-8 rounded-xl border border-line bg-surface p-4">
        <summary className="cursor-pointer rounded text-sm font-medium">Use a demo account</summary>
        <p className="mt-2 text-[13px] text-muted">These work only after the demo data is loaded with seed.py. Password: Demo@123</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {DEMO_ACCOUNTS.map((a) => (
            <button key={a.email} type="button" onClick={() => { setEmail(a.email); setPassword("Demo@123"); }} className="btn-secondary">{a.label}</button>
          ))}
        </div>
      </details>
    </AuthShell>
  );
};
