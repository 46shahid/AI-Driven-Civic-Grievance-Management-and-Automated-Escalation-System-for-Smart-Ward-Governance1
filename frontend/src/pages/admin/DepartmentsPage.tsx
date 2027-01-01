import React, { useState } from "react";
import { createDepartment, listDepartments } from "../../services/admin";
import { apiErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { useAsync } from "../../hooks/useAsync";
import { Card, EmptyState, ErrorState, Field, PageHeader, Skeleton } from "../../components/ui";

export const DepartmentsPage: React.FC = () => {
  const { data, error, reload } = useAsync(listDepartments);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try { await createDepartment({ name, description }); showToast("Department added", "success"); setName(""); setDescription(""); await reload(); }
    catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(false); }
  };
  return (
    <>
      <PageHeader title="Departments" description="Complaints are sent to a department by category." />
      <Card title="Add a department" className="mb-6">
        <form onSubmit={submit} className="grid items-end gap-4 sm:grid-cols-[1fr_1.5fr_auto]">
          <Field label="Name"><input className="input" required value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Description (optional)"><input className="input" value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
          <button type="submit" className="btn-primary" disabled={busy}>Add</button>
        </form>
      </Card>
      <div className="card !p-0">
        {data.length === 0 ? <EmptyState title="No departments yet" /> : (
          <ul className="divide-y divide-line">{data.map((d) => <li key={d.id} className="px-5 py-4"><p className="text-sm font-medium">{d.name}</p>{d.description && <p className="mt-0.5 text-sm text-muted">{d.description}</p>}</li>)}</ul>
        )}
      </div>
    </>
  );
};
