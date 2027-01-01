import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { resetPassword } from "../../services/auth";
import { apiErrorMessage } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { PASSWORD_HINT, PASSWORD_MIN } from "../../utils/password";
import { Field } from "../../components/ui";
import { AuthShell } from "./AuthShell";

export const ResetPasswordPage: React.FC = () => {
  const [token] = useState(() => window.location.hash.slice(1));
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  // Take the secret out of the address bar and the browser history.
  useEffect(() => { if (window.location.hash) window.history.replaceState(window.history.state, "", window.location.pathname); }, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const message = await resetPassword(token, password);
      logout();
      showToast(message, "success");
      navigate("/login");
    } catch (err) { setError(apiErrorMessage(err)); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Choose a new password" description="You will be signed out on every device.">
      {token ? (
        <form onSubmit={submit} className="space-y-5">
          {error && <p role="alert" className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">{error}</p>}
          <Field label="New password" hint={PASSWORD_HINT}><input className="input" type="password" autoComplete="new-password" required minLength={PASSWORD_MIN} value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <button className="btn-primary w-full" disabled={busy} type="submit">{busy ? "Saving…" : "Save password"}</button>
        </form>
      ) : <p role="alert" className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">This page needs the full link you were given. Open it again, or ask for a new one.</p>}
      <p className="mt-6 text-sm text-muted"><Link to="/forgot-password" className="link">Ask for a new link</Link></p>
    </AuthShell>
  );
};
