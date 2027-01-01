import React from "react";
import { getAnalytics } from "../services/dashboard";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { ChartCard, toData } from "../components/charts";
import { SlaRiskPanel } from "../components/RiskPanels";
import { ErrorState, PageHeader, Skeleton } from "../components/ui";
import { byPriorityOrder, humanize } from "../utils/format";

const month = (key: string) => {
  const [y, m] = key.split("-").map(Number);
  return m ? new Date(y, m - 1, 1).toLocaleDateString(undefined, { month: "short", year: "2-digit" }) : key;
};

export const AnalyticsPage: React.FC = () => {
  const admin = useAuth().user!.role === "ADMIN";
  const { data, error, reload } = useAsync(async () => {
    const [complaints, status, priority, departments] = await Promise.all([
      getAnalytics("complaints"), getAnalytics("status"), getAnalytics("priority"), admin ? getAnalytics("departments") : null,
    ]);
    return { complaints, status, priority, departments };
  }, [admin]);
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton variant="cards" />;
  const trend = Object.fromEntries(Object.entries(data.complaints.monthlyTrend as Record<string, number>).sort(([a], [b]) => a.localeCompare(b)));
  return (
    <>
      <PageHeader title="Analytics" description={admin ? "All departments." : "Your department."} />
      <div className="grid gap-6 lg:grid-cols-2">
        <ChartCard className="lg:col-span-2" title="Complaints per month" kind="line" data={toData(trend, month)} />
        <ChartCard title="By category" data={toData(data.complaints.byCategory)} />
        {data.departments && <ChartCard title="By department" data={toData(data.departments.complaintsByDepartment)} />}
        <ChartCard title="By status" data={toData(data.status.byStatus, (k) => (k === "AI_ANALYZED" ? "Needs officer" : humanize(k)))} />
        <ChartCard className={admin ? "" : "lg:col-span-2"} title="By priority" data={toData(byPriorityOrder(data.priority.byPriority), humanize)} sort={false} />
        <div className="min-w-0 lg:col-span-2"><SlaRiskPanel canRetrain={admin} /></div>
      </div>
    </>
  );
};
