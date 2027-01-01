import React, { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { acknowledgeEscalation, listEscalations } from "../services/admin";
import { apiErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useAsync } from "../hooks/useAsync";
import { Badge, type Tone } from "../components/StatusBadge";
import { EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";
import { formatDateTime, humanize } from "../utils/format";

const TONE: Record<string, Tone> = { OPEN: "bad", ACKNOWLEDGED: "info" };

export const EscalationsPage: React.FC = () => {
  const { user } = useAuth();
  const { data, error, reload } = useAsync<any[]>(listEscalations);
  const [busy, setBusy] = useState<number | null>(null);
  const { showToast } = useToast();
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const acknowledge = async (id: number) => {
    setBusy(id);
    try { await acknowledgeEscalation(id); showToast("Escalation acknowledged", "success"); await reload(); }
    catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(null); }
  };
  const admin = user!.role === "ADMIN";
  return (
    <>
      <PageHeader title="Escalations" description={admin ? "Missed deadlines and early warnings in every department." : "Missed deadlines and early warnings sent to you."} />
      <div className="card !p-0">
        {data.length === 0 ? <EmptyState title="No escalations" icon={<CheckCircle2 className="h-5 w-5" />} /> : (
          <ul className="divide-y divide-line">
            {data.map((e) => (
              <li key={e.id} className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
                <div className="min-w-0 flex-1 basis-64">
                  <div className="flex flex-wrap items-center gap-2"><Link className="link text-sm" to={`/complaints/${e.complaint_id}`}>Complaint #{e.complaint_id}</Link><Badge tone={TONE[e.status]}>{humanize(e.status)}</Badge></div>
                  <p className="mt-1.5 break-words text-sm">{e.reason}</p>
                  <p className="mt-1 text-[13px] text-muted">{formatDateTime(e.escalated_at)}</p>
                </div>
                {e.status === "OPEN" && !admin && <button className="btn-secondary" disabled={busy === e.id} onClick={() => acknowledge(e.id)}>Acknowledge</button>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
};
