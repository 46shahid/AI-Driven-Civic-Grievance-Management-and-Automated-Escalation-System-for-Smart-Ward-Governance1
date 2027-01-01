import React, { useState } from "react";
import { useToast } from "../context/ToastContext";
import { useAsync } from "../hooks/useAsync";
import { apiErrorMessage } from "../services/api";
import { authOptions, fetchMe, sendConfirmation, setEmailUpdates } from "../services/auth";
import { Card } from "./ui";

/** Residents choose whether to hear about their complaints by email. Hidden where the installation sends no email. */
export const EmailUpdates: React.FC<{ onlyIfUnconfirmed?: boolean }> = ({ onlyIfUnconfirmed = false }) => {
  const { data, reload } = useAsync(async () => {
    const [options, me] = await Promise.all([authOptions(), fetchMe()]);
    return { available: options.emailUpdates, me };
  });
  const { showToast } = useToast();
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [choice, setChoice] = useState<boolean | null>(null); // shown while it is being saved
  if (!data?.available || (onlyIfUnconfirmed && data.me.email_confirmed)) return null;
  const { me } = data;

  const run = async (action: () => Promise<string>) => {
    setBusy(true);
    try { const message = await action(); await reload(); showToast(message, "success"); }
    catch (err) { showToast(apiErrorMessage(err), "error"); }
    finally { setBusy(false); setChoice(null); }
  };
  const send = () => run(async () => { const message = await sendConfirmation(); setSent(true); return message; });

  return (
    <Card title="Updates by email" description="When your complaint gets an officer, is delayed, fixed, sent back or not accepted.">
      {me.email_confirmed ? (
        <label className="flex min-h-[44px] cursor-pointer items-center gap-3 text-sm">
          <input type="checkbox" className="h-5 w-5 accent-[rgb(var(--brand))]" checked={choice ?? me.email_updates} disabled={busy}
            onChange={(e) => { const on = e.target.checked; setChoice(on); void run(async () => (await setEmailUpdates(on)).message); }} />
          <span>Send updates to <span className="break-all font-medium">{me.email}</span></span>
        </label>
      ) : (
        <>
          <p className="mb-4 text-sm">{sent ? "We sent a link to" : "First confirm that you can read email at"} <span className="break-all font-medium">{me.email}</span>.{sent && " Open it within 3 days. If it does not arrive, look in your spam folder."}</p>
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => void send()}>{sent ? "Send again" : "Send a confirmation link"}</button>
        </>
      )}
    </Card>
  );
};
