import React from "react";
import { AlertOctagon, ArrowUpRight, CheckCircle2, Copy, FileText, Inbox } from "lucide-react";
import { getAdminDashboard } from "../../services/dashboard";
import { useAsync } from "../../hooks/useAsync";
import { ErrorState, PageHeader, Skeleton, StatCard } from "../../components/ui";
import { MapCard } from "../ComplaintsPage";

export const AdminDashboard: React.FC = () => {
  const { data, error, reload } = useAsync<any>(getAdminDashboard);
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton variant="cards" />;
  return (
    <>
      <PageHeader title="Dashboard" description="All departments." />
      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
        <StatCard label="Complaints" value={data.totalComplaints} icon={<FileText className="h-5 w-5" />} to="/admin/complaints" />
        <StatCard label="Open" value={data.openComplaints} icon={<Inbox className="h-5 w-5" />} tone="warn" to="/admin/complaints?view=open" />
        <StatCard label="Resolved" value={data.resolvedComplaints} icon={<CheckCircle2 className="h-5 w-5" />} tone="good" to="/admin/complaints?view=resolved" />
        <StatCard label="Critical" value={data.criticalComplaints} icon={<AlertOctagon className="h-5 w-5" />} tone="bad" to="/admin/complaints?view=critical" />
        <StatCard label="Escalated" value={data.escalatedComplaints} icon={<ArrowUpRight className="h-5 w-5" />} tone="bad" to="/admin/escalations" />
        <StatCard label="Possible duplicates" value={data.duplicateComplaints} icon={<Copy className="h-5 w-5" />} />
      </div>
      <MapCard />
    </>
  );
};
