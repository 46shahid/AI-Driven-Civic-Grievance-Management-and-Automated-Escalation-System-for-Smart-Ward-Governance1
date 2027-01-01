import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { apiErrorMessage } from "../../services/api";
import { authOptions } from "../../services/auth";
import { Field } from "../../components/ui";
import { PASSWORD_HINT, PASSWORD_MIN } from "../../utils/password";
import { AuthShell } from "./AuthShell";

export const RegisterPage: React.FC = () => {
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { register } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true); setError("");
    try {
      await register(form.name, form.email, form.password);
      const { emailUpdates } = await authOptions().catch(() => ({ emailUpdates: false }));
      showToast(emailUpdates ? "Account created. We sent you a link to confirm your email address." : "Account created", "success");
      navigate("/dashboard");
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell title="Create your account" description="For residents who want to report and follow civic issues.">
      <form onSubmit={submit} className="space-y-5">
        {error && <p role="alert" className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">{error}</p>}
        <Field label="Full name"><input className="input" autoComplete="name" required minLength={2} value={form.name} onChange={set("name")} /></Field>
        <Field label="Email"><input className="input" type="email" autoComplete="email" required value={form.email} onChange={set("email")} /></Field>
        <Field label="Password" hint={PASSWORD_HINT}><input className="input" type="password" autoComplete="new-password" minLength={PASSWORD_MIN} required value={form.password} onChange={set("password")} /></Field>
        <button className="btn-primary w-full" disabled={loading} type="submit">{loading ? "Creating account…" : "Create account"}</button>
      </form>
      <p className="mt-6 text-sm text-muted">Already registered? <Link to="/login" className="link">Sign in</Link></p>
    </AuthShell>
  );
};
