import React, { useEffect, useRef, useState } from "react";
import { Plus } from "lucide-react";
import { createResetLink, createUser, listDepartments, listUsers, updateUser } from "../../services/admin";
import { apiErrorMessage } from "../../services/api";
import type { User } from "../../types";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { useAsync } from "../../hooks/useAsync";
import { ROLE } from "../../layouts/AppLayout";
import { Badge } from "../../components/StatusBadge";
import { PASSWORD_HINT, PASSWORD_MIN } from "../../utils/password";
import { Card, ConfirmDialog, ErrorState, Field, PageHeader, Skeleton } from "../../components/ui";

const BLANK = { name: "", email: "", password: "", role: "OFFICER", department_id: "" };

export const UsersPage: React.FC = () => {
  const me = useAuth().user!;
  const { data, error, reload } = useAsync(async () => {
    const [users, departments] = await Promise.all([listUsers(), listDepartments()]);
    return { users, departments };
  });
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(BLANK);
  const [busy, setBusy] = useState(false);
  const [disabling, setDisabling] = useState<User | null>(null);
  const [link, setLink] = useState<{ user: User; link: string; hours: number } | null>(null);
  const [resetting, setResetting] = useState<User | null>(null);
  const linkCard = useRef<HTMLDivElement>(null);
  const { showToast } = useToast();
  useEffect(() => { if (link) linkCard.current?.focus(); }, [link]);
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const set = (k: keyof typeof BLANK) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });
  const run = async (work: () => Promise<unknown>, done: string) => {
    setBusy(true);
    try { await work(); showToast(done, "success"); await reload(); return true; }
    catch (err) { showToast(apiErrorMessage(err), "error"); return false; } finally { setBusy(false); }
  };
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await run(() => createUser({ ...form, department_id: form.department_id ? Number(form.department_id) : null }), "User created")) { setForm(BLANK); setAdding(false); }
  };
  const staff = form.role === "OFFICER" || form.role === "DEPARTMENT_HEAD";
  const department = (u: User) => data.departments.find((d) => d.id === u.department_id)?.name;

  return (
    <>
      <PageHeader title="Users" description="Officers, department heads, administrators and citizens." actions={<button className="btn-primary" aria-expanded={adding} onClick={() => setAdding(!adding)}><Plus className="h-4 w-4" /> Add user</button>} />
      {adding && (
        <Card title="New user" className="mb-6">
          <form onSubmit={submit} className="grid gap-5 sm:grid-cols-2">
            <Field label="Full name"><input className="input" required value={form.name} onChange={set("name")} autoComplete="off" /></Field>
            <Field label="Email"><input className="input" type="email" required value={form.email} onChange={set("email")} autoComplete="off" /></Field>
            <Field label="Temporary password" hint={PASSWORD_HINT}><input className="input" type="password" required minLength={PASSWORD_MIN} value={form.password} onChange={set("password")} autoComplete="new-password" /></Field>
            <Field label="Role"><select className="input" value={form.role} onChange={set("role")}>{["OFFICER", "DEPARTMENT_HEAD", "ADMIN", "CITIZEN"].map((r) => <option key={r} value={r}>{ROLE[r]}</option>)}</select></Field>
            <Field label="Department" hint={staff ? "Officers and heads need one to receive complaints." : undefined}><select className="input" required={staff} value={form.department_id} onChange={set("department_id")}><option value="">None</option>{data.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></Field>
            <div className="flex items-end gap-3 sm:col-span-2"><button type="submit" className="btn-primary" disabled={busy}>Create user</button><button type="button" className="btn-secondary" onClick={() => setAdding(false)}>Cancel</button></div>
          </form>
        </Card>
      )}
      {link && (
        <div ref={linkCard} tabIndex={-1} role="region" aria-label="Password reset link" className="mb-6 rounded-2xl">
          <Card title={`Reset link for ${link.user.name}`} description={`Works once, for ${link.hours} hours. It is not shown again. Give it only to this person, after checking who they are.`}>
            <div className="flex flex-wrap items-end gap-3">
              <Field label="Link" className="min-w-0 flex-1 basis-64"><input className="input" readOnly value={link.link} onFocus={(e) => e.target.select()} /></Field>
              <button className="btn-primary" onClick={() => navigator.clipboard.writeText(link.link).then(() => showToast("Link copied", "success"), () => showToast("Select the link and copy it", "error"))}>Copy</button>
              <button className="btn-secondary" onClick={() => setLink(null)}>Done</button>
            </div>
          </Card>
        </div>
      )}
      <div className="card !p-0">
        <ul className="divide-y divide-line">
          {data.users.map((u) => (
            <li key={u.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-3.5 text-sm">
              <div className="min-w-0 flex-1 basis-56"><p className="truncate font-medium">{u.name}</p><p className="truncate text-[13px] text-muted">{u.email}</p></div>
              <div className="basis-52"><p>{ROLE[u.role]}</p>{department(u) && <p className="text-[13px] text-muted">{department(u)}</p>}</div>
              <Badge tone={u.is_active ? "good" : "neutral"}>{u.is_active ? "Active" : "Disabled"}</Badge>
              <button className="btn-secondary" aria-label={`Reset password for ${u.name}`} disabled={busy || !u.is_active} onClick={() => setResetting(u)}>Reset password</button>
              <button className="btn-secondary min-w-[88px]" aria-label={`${u.is_active ? "Disable" : "Enable"} ${u.name}`} disabled={busy || u.id === me.id} title={u.id === me.id ? "You cannot disable your own account" : undefined}
                onClick={() => (u.is_active ? setDisabling(u) : run(() => updateUser(u.id, { is_active: true }), "User enabled"))}>{u.is_active ? "Disable" : "Enable"}</button>
            </li>
          ))}
        </ul>
      </div>
      <ConfirmDialog open={!!disabling} title={`Disable ${disabling?.name || ""}?`} confirmLabel="Disable" busy={busy} onClose={() => setDisabling(null)}
        onConfirm={async () => { await run(() => updateUser(disabling!.id, { is_active: false }), "User disabled"); setDisabling(null); }}>
        They can no longer sign in. Their open complaints stay assigned to them until you reassign them.
      </ConfirmDialog>
      <ConfirmDialog open={!!resetting} title={`Create a reset link for ${resetting?.name || ""}?`} confirmLabel="Create link" busy={busy} onClose={() => setResetting(null)}
        onConfirm={async () => { const user = resetting!; await run(async () => setLink({ user, ...(await createResetLink(user.id)) }), "Reset link created"); setResetting(null); }}>
        Their current password keeps working until they use the link. Any earlier link stops working. This is written to the audit log.
      </ConfirmDialog>
    </>
  );
};
