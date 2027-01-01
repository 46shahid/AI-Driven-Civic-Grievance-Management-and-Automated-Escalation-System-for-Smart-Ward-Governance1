import React from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, CheckCircle2, FileText, Hourglass, PlusCircle } from "lucide-react";
import { getCitizenDashboard } from "../../services/dashboard";
import { useAsync } from "../../hooks/useAsync";
import { PriorityBadge, StatusBadge } from "../../components/StatusBadge";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton, StatCard } from "../../components/ui";

export const CitizenDashboard: React.FC = () => {
  const { data, error, reload } = useAsync<any>(getCitizenDashboard);
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton variant="cards" />;
  const report = <Link to="/complaints/new" className="btn-primary"><PlusCircle className="h-4 w-4" /> Report an issue</Link>;
  return (
    <>
      <PageHeader title="Dashboard" description="The issues you have reported." actions={report} />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Reported" value={data.totalComplaints} icon={<FileText className="h-5 w-5" />} to="/complaints" />
        <StatCard label="Active" value={data.activeComplaints} icon={<Hourglass className="h-5 w-5" />} tone="warn" to="/complaints?view=open" />
        <StatCard label="Resolved" value={data.resolvedComplaints} icon={<CheckCircle2 className="h-5 w-5" />} tone="good" to="/complaints?view=resolved" />
        <StatCard label="Escalated" value={data.escalatedComplaints} icon={<ArrowUpRight className="h-5 w-5" />} tone="bad" to="/complaints?view=escalated" />
      </div>
      <Card title="Recent complaints" action={data.recentComplaints.length > 0 && <Link className="link text-sm" to="/complaints">View all</Link>}>
        {data.recentComplaints.length === 0 ? <EmptyState title="You have not reported anything yet" action={report} /> : (
          <ul className="divide-y divide-line">
            {data.recentComplaints.map((c: any) => (
              <li key={c.id} className="relative flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3.5">
                <div className="min-w-0"><Link to={`/complaints/${c.id}`} className="break-words text-sm font-medium after:absolute after:inset-0 hover:text-brand">{c.title}</Link><p className="text-[13px] text-muted">#{c.id}{c.category ? `, ${c.category}` : ""}</p></div>
                <div className="flex gap-2"><PriorityBadge priority={c.priority} /><StatusBadge status={c.status} /></div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
};
