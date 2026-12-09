import React, { useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { getAssignableOfficers, assignToOfficer } from "../services/complaints";
import { useToast } from "../context/ToastContext";
import { apiErrorMessage } from "../services/api";

/** For an admin or department head: give a complaint that is waiting for an officer to someone. */
export const AssignOfficerPanel: React.FC<{ complaintId: number; onAssigned: () => void }> = ({ complaintId, onAssigned }) => {
  const [data, setData] = useState<any | null>(null);
  const [officerId, setOfficerId] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();

  useEffect(() => {
    getAssignableOfficers(complaintId).then((d) => {
      setData(d);
      if (d.officers.length) setOfficerId(String(d.officers[0].id));
    }).catch(() => setData(null));
  }, [complaintId]);

  if (!data) return null;
  const assign = async () => {
    setBusy(true);
    try { const r = await assignToOfficer(complaintId, Number(officerId)); showToast(r.message || "Assigned", "success"); onAssigned(); }
    catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(false); }
  };
  return (
    <div className="card border-amber-200 bg-amber-50">
      <h2 className="font-semibold text-amber-800 mb-1 flex items-center gap-2"><UserPlus className="w-4 h-4" /> Waiting for an officer</h2>
      <p className="text-sm text-amber-700 mb-3">
        Department: <b>{data.complaintDepartment}</b>.{" "}
        {data.officers.some((o: any) => o.sameDepartment) ? "Choose who should handle it." : "This department has no officer yet; choose one from another department, or add an officer under Users."}
      </p>
      {data.officers.length === 0 ? (
        <p className="text-sm text-amber-700">No active officers are available.</p>
      ) : (
        <div className="flex gap-3 flex-wrap items-center">
          <select className="input max-w-md" value={officerId} onChange={(e) => setOfficerId(e.target.value)}>
            {data.officers.map((o: any) => (
              <option key={o.id} value={o.id}>{o.name} · {o.department} · {o.openComplaints} open</option>
            ))}
          </select>
          <button className="btn-primary" onClick={assign} disabled={busy || !officerId}><UserPlus className="w-4 h-4" /> Assign</button>
        </div>
      )}
    </div>
  );
};
