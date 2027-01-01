import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { confirmEmail, stopEmails } from "../../services/auth";
import { apiErrorMessage } from "../../services/api";
import { AuthShell } from "./AuthShell";

const KINDS = {
  confirm: { title: "Confirm your email address", description: "You will then get updates about your complaints by email. You can stop them at any time.", button: "Confirm address", run: confirmEmail },
  stop: { title: "Stop updates by email", description: "You can still follow your complaints in the app.", button: "Stop emails", run: stopEmails },
};

/** Where the links in emails lead. It waits for a click, because some mail systems open every link to check it. */
export const EmailLinkPage: React.FC<{ kind: keyof typeof KINDS }> = ({ kind }) => {
  const { title, description, button, run } = KINDS[kind];
  const [token] = useState(() => window.location.hash.slice(1));
  const [done, setDone] = useState("");
  const [error, setError] = useState(token ? "" : "This page needs the full link from the email. Open it again from there.");
  const [busy, setBusy] = useState(false);
  // Take the secret out of the address bar and the browser history.
  useEffect(() => { if (window.location.hash) window.history.replaceState(window.history.state, "", window.location.pathname); }, []);

  const submit = async () => {
    setBusy(true); setError("");
    try { setDone(await run(token)); } catch (err) { setError(apiErrorMessage(err)); } finally { setBusy(false); }
  };

  return (
    <AuthShell title={title} description={done ? "" : description}>
      {error && <p role="alert" className="mb-5 rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">{error}</p>}
      <output className={done ? "block rounded-xl border border-line bg-raised px-4 py-3 text-sm" : "sr-only"}>{done}</output>
      {token && !done && <button type="button" className="btn-primary w-full" disabled={busy} onClick={() => void submit()}>{busy ? "Please wait…" : button}</button>}
      <p className="mt-6 text-sm text-muted"><Link to="/" className="link">Go to CivicAI</Link></p>
    </AuthShell>
  );
};
