import React, { useState } from "react";
import { Link } from "react-router-dom";
import { authOptions, forgotPassword } from "../../services/auth";
import { apiErrorMessage } from "../../services/api";
import { useAsync } from "../../hooks/useAsync";
import { ErrorState, Field, Skeleton } from "../../components/ui";
import { AuthShell } from "./AuthShell";

export const ForgotPasswordPage: React.FC = () => {
  const { data, error: loadError, reload } = useAsync(authOptions);
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try { setSent(await forgotPassword(email)); } catch (err) { setError(apiErrorMessage(err)); } finally { setBusy(false); }
  };

  return (
    <AuthShell title="Reset your password" description={data && !data.resetByEmail ? "An administrator can create a reset link for you." : "We will email you a link to choose a new one."}>
      {loadError && !data ? <ErrorState message={loadError} onRetry={reload} /> : !data ? <Skeleton /> : sent ? (
        <div role="status" className="rounded-xl border border-good/30 bg-good/10 px-4 py-3 text-sm"><p className="font-medium">{sent}</p><p className="mt-1">It can take a few minutes. Check your spam folder too.</p></div>
      ) : data.resetByEmail ? (
        <form onSubmit={submit} className="space-y-5">
          {error && <p role="alert" className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">{error}</p>}
          <Field label="Email"><input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <button className="btn-primary w-full" disabled={busy} type="submit">{busy ? "Sending…" : "Send reset link"}</button>
        </form>
      ) : (
        <p className="rounded-xl border border-line bg-raised px-4 py-3 text-sm">This installation does not send email. Contact your ward office and ask an administrator for a password reset link. They should check that it is really you.</p>
      )}
      <p className="mt-6 text-sm text-muted"><Link to="/login" className="link">Back to sign in</Link></p>
    </AuthShell>
  );
};
