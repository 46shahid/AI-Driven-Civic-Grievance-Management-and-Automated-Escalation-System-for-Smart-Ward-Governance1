import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useTheme, type ThemeChoice } from "../context/ThemeContext";
import { ROLE, initials } from "../layouts/AppLayout";
import { useToast } from "../context/ToastContext";
import { apiErrorMessage } from "../services/api";
import { signOutEverywhere } from "../services/auth";
import { PASSWORD_HINT, PASSWORD_MIN } from "../utils/password";
import { EmailUpdates } from "../components/EmailUpdates";
import { Card, ConfirmDialog, Field, PageHeader } from "../components/ui";

const THEMES: [ThemeChoice, string][] = [["light", "Light"], ["dark", "Dark"], ["system", "Match device"]];

const SecurityCards: React.FC = () => {
  const { changePassword, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({ current: "", next: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [leaving, setLeaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await changePassword(form.current, form.next);
      setForm({ current: "", next: "" });
      showToast("Password changed. Other devices are signed out.", "success");
    } catch (err) { setError(apiErrorMessage(err)); } finally { setBusy(false); }
  };
  const leave = async () => {
    setBusy(true);
    try { await signOutEverywhere(); logout(); navigate("/login"); }
    catch (err) { showToast(apiErrorMessage(err), "error"); setBusy(false); setLeaving(false); }
  };

  return (
    <>
      <Card title="Change password" description="This signs you out on your other devices.">
        <form onSubmit={submit} className="space-y-5">
          {error && <p role="alert" className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-3 text-sm text-bad">{error}</p>}
          <Field label="Current password"><input className="input" type="password" autoComplete="current-password" required value={form.current} onChange={(e) => setForm({ ...form, current: e.target.value })} /></Field>
          <Field label="New password" hint={PASSWORD_HINT}><input className="input" type="password" autoComplete="new-password" required minLength={PASSWORD_MIN} value={form.next} onChange={(e) => setForm({ ...form, next: e.target.value })} /></Field>
          <button className="btn-primary" disabled={busy} type="submit">{busy ? "Saving…" : "Change password"}</button>
        </form>
      </Card>
      <Card title="Sessions" description="Use this if you lost a phone or used a shared computer.">
        <button className="btn-secondary" onClick={() => setLeaving(true)}>Sign out on every device</button>
      </Card>
      <ConfirmDialog open={leaving} title="Sign out on every device?" confirmLabel="Sign out everywhere" busy={busy} onClose={() => setLeaving(false)} onConfirm={leave}>
        This includes the device you are using now.
      </ConfirmDialog>
    </>
  );
};

export const ProfilePage: React.FC = () => {
  const user = useAuth().user!;
  const { choice, setChoice } = useTheme();
  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Profile and settings" />
      <div className="space-y-6">
        <Card>
          <div className="flex items-center gap-4">
            <span aria-hidden className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-brand/10 text-lg font-semibold text-brand">{initials(user.name)}</span>
            <div className="min-w-0"><h2 className="truncate text-lg font-semibold">{user.name}</h2><p className="truncate text-sm text-muted">{user.email}</p><p className="text-sm text-muted">{ROLE[user.role]}</p></div>
          </div>
        </Card>
        <Card title="Appearance" description="Saved on this device.">
          <fieldset><legend className="sr-only">Theme</legend>
            <div className="grid grid-cols-3 gap-3">
              {THEMES.map(([value, label]) => (
                <label key={value} className={`flex min-h-[48px] cursor-pointer items-center justify-center rounded-xl border px-2 text-center text-sm font-medium transition-colors focus-within:ring-2 focus-within:ring-brand ${choice === value ? "border-brand bg-brand/10 text-brand" : "border-line hover:bg-raised"}`}>
                  <input type="radio" name="theme" className="sr-only" checked={choice === value} onChange={() => setChoice(value)} />{label}
                </label>
              ))}
            </div>
          </fieldset>
        </Card>
        {user.role === "CITIZEN" && <EmailUpdates />}
        <SecurityCards />
      </div>
    </div>
  );
};
