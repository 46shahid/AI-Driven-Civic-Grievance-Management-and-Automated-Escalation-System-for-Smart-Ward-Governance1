import React from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowUpRight, BadgeCheck, CheckCircle2, ClipboardList, Clock, PlayCircle } from "lucide-react";
import { getOfficerDashboard } from "../../services/dashboard";
import { listComplaints } from "../../services/complaints";
import { useAsync } from "../../hooks/useAsync";
import { PriorityBadge, RiskBadge, StatusBadge } from "../../components/StatusBadge";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, StatCard } from "../../components/ui";

export const OfficerDashboard: React.FC = () => {
  const { data, error, reload } = useAsync(async () => {
    const [stats, complaints] = await Promise.all([getOfficerDashboard(), listComplaints()]);
    const next = complaints.filter((c) => !["RESOLVED", "CLOSED", "REJECTED"].includes(c.status))
      .sort((a, b) => Number(b.status === "ESCALATED") - Number(a.status === "ESCALATED") || (b.priority_score || 0) - (a.priority_score || 0)).slice(0, 6);
    return { stats, next };
  });
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton variant="cards" />;
  const s = data.stats;
  return (
    <>
      <PageHeader title="Dashboard" description="Your assigned work." />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Assigned" value={s.assigned} icon={<ClipboardList className="h-5 w-5" />} to="/officer/complaints" />
        <StatCard label="Awaiting acknowledgement" value={s.awaitingAcknowledgement} icon={<Clock className="h-5 w-5" />} tone="warn" />
        <StatCard label="Overdue" value={s.overdue} icon={<AlertTriangle className="h-5 w-5" />} tone="bad" />
        <StatCard label="Escalated" value={s.escalated} icon={<ArrowUpRight className="h-5 w-5" />} tone="bad" to="/officer/complaints?view=escalated" />
        <StatCard label="Acknowledged" value={s.acknowledged} icon={<BadgeCheck className="h-5 w-5" />} />
        <StatCard label="In progress" value={s.inProgress} icon={<PlayCircle className="h-5 w-5" />} />
        <StatCard label="Resolved" value={s.resolved} icon={<CheckCircle2 className="h-5 w-5" />} tone="good" to="/officer/complaints?view=resolved" />
      </div>
      <Card title="Do next" description="Escalated first, then by priority." action={<Link className="link text-sm" to="/officer/complaints">View all</Link>}>
        {data.next.length === 0 ? <EmptyState title="No open work" description="New assignments appear here." /> : (
          <ul className="divide-y divide-line">
            {data.next.map((c) => (
              <li key={c.id} className="relative flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3.5">
                <div className="min-w-0"><Link to={`/officer/complaints/${c.id}`} className="break-words text-sm font-medium after:absolute after:inset-0 hover:text-brand">{c.title}</Link><p className="text-[13px] text-muted">#{c.id}, {c.category}</p></div>
                <div className="flex flex-wrap gap-2"><PriorityBadge priority={c.priority} /><RiskBadge risk={c.breach_risk} method={c.breach_risk_method} /><StatusBadge status={c.status} /></div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
};
