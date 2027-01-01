import React, { useState } from "react";
import { assignToOfficer, getAssignableOfficers, reassignComplaint } from "../services/complaints";
import { apiErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useAsync } from "../hooks/useAsync";
import { Card, Field } from "./ui";

interface Officer { id: number; name: string; department: string; openComplaints: number; sameDepartment: boolean }

/** For an admin or department head: give a complaint to an officer, or move it to another one. */
export const OfficerPicker: React.FC<{ complaintId: number; currentOfficerId?: number; onDone: () => void }> = ({ complaintId, currentOfficerId, onDone }) => {
  const moving = currentOfficerId !== undefined;
  const { data, error } = useAsync<{ complaintDepartment: string; officers: Officer[] }>(() => getAssignableOfficers(complaintId), [complaintId, currentOfficerId]);
  const [choice, setChoice] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();

  const title = moving ? "Reassign" : "Needs an officer";
  if (error) return <Card title={title}><p role="alert" className="text-sm text-bad">{error}</p></Card>;
  if (!data) return <div className="skeleton h-40 rounded-2xl" />;
  const officers = data.officers.filter((o) => o.id !== currentOfficerId);
  const selected = choice || String(officers[0]?.id ?? "");

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (moving) await reassignComplaint(complaintId, Number(selected), reason.trim() || undefined);
      else await assignToOfficer(complaintId, Number(selected));
      showToast(moving ? "Complaint reassigned with new deadlines" : "Complaint assigned", "success");
      setChoice(""); setReason("");
      onDone();
    } catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(false); }
  };

  return (
    <Card title={title} description={`Department: ${data.complaintDepartment}`}>
      {officers.length === 0 ? <p className="text-sm text-muted">{moving ? "No other active officer is available." : "No active officer is available. An administrator can add one under Users."}</p> : (
        <form onSubmit={save} className="space-y-4">
          <Field label="Officer">
            <select className="input" value={selected} onChange={(e) => setChoice(e.target.value)}>
              {officers.map((o) => <option key={o.id} value={o.id}>{o.name}, {o.department} ({o.openComplaints} open)</option>)}
            </select>
          </Field>
          {moving && <Field label="Reason (optional)"><input className="input" value={reason} onChange={(e) => setReason(e.target.value)} /></Field>}
          <button type="submit" className={moving ? "btn-secondary" : "btn-primary"} disabled={busy}>{moving ? "Reassign" : "Assign"}</button>
        </form>
      )}
    </Card>
  );
};
