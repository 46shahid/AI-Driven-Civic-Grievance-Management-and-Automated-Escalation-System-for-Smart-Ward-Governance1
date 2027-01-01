import React from "react";
import { AlertTriangle, ArrowUpRight, CheckCircle2, Clock, FileText } from "lucide-react";
import { getDepartmentDashboard } from "../../services/dashboard";
import { useAsync } from "../../hooks/useAsync";
import { ChartCard, toData } from "../../components/charts";
import { SlaRiskPanel } from "../../components/RiskPanels";
import { ErrorState, PageHeader, Skeleton, StatCard } from "../../components/ui";
import { byPriorityOrder, humanize } from "../../utils/format";

export const HeadDashboard: React.FC = () => {
  const { data, error, reload } = useAsync<any>(getDepartmentDashboard);
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton variant="cards" />;
  return (
    <>
      <PageHeader title="Dashboard" description="How your department is doing." />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Complaints" value={data.departmentComplaintCount} icon={<FileText className="h-5 w-5" />} to="/head/complaints" />
        <StatCard label="Awaiting acknowledgement" value={data.pendingAcknowledgement} icon={<Clock className="h-5 w-5" />} tone="warn" />
        <StatCard label="Overdue" value={data.overdue} icon={<AlertTriangle className="h-5 w-5" />} tone="bad" />
        <StatCard label="Escalated" value={data.escalated} icon={<ArrowUpRight className="h-5 w-5" />} tone="bad" to="/head/escalations" />
        <StatCard label="Resolved" value={data.resolved} icon={<CheckCircle2 className="h-5 w-5" />} tone="good" to="/head/complaints?view=resolved" />
      </div>
      <div className="space-y-6">
        {data.priorityDistribution && <ChartCard title="Complaints by priority" data={toData(byPriorityOrder(data.priorityDistribution), humanize)} sort={false} />}
        <SlaRiskPanel />
      </div>
    </>
  );
};
