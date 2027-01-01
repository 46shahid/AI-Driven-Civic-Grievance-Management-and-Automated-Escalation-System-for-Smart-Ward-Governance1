import React, { lazy, Suspense, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { PlusCircle, Search } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { listComplaints } from "../services/complaints";
import { getAnalytics } from "../services/dashboard";
import type { Complaint } from "../types";
import { PriorityBadge, RiskBadge, StatusBadge } from "../components/StatusBadge";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";
import { formatDate } from "../utils/format";

const HeatMap = lazy(async () => ({ default: (await import("../components/maps")).HeatMap }));

const DONE = ["RESOLVED", "CLOSED", "REJECTED"];
const WAITING = ["SUBMITTED", "AI_ANALYZED"];
const VIEWS: Record<string, [label: string, match: (c: Complaint) => boolean]> = {
  all: ["All", () => true],
  open: ["Open", (c) => !DONE.includes(c.status)],
  waiting: ["Needs officer", (c) => WAITING.includes(c.status)],
  escalated: ["Escalated", (c) => c.status === "ESCALATED"],
  critical: ["Critical", (c) => c.priority === "CRITICAL"],
  resolved: ["Resolved", (c) => ["RESOLVED", "CLOSED"].includes(c.status)],
};
const RANK: Record<string, number> = { CRITICAL: 3, HIGH: 2, MEDIUM: 1, LOW: 0 };
const PAGE = 25;
const HEADING: Record<string, [string, string]> = {
  CITIZEN: ["My complaints", "Everything you have reported."],
  OFFICER: ["Assigned to me", "Complaints you are responsible for."],
  DEPARTMENT_HEAD: ["Department complaints", "Every complaint in your department."],
  ADMIN: ["All complaints", "Every complaint in every department."],
};

export const ComplaintsPage: React.FC = () => {
  const { user } = useAuth();
  const role = user!.role;
  const manager = role === "ADMIN" || role === "DEPARTMENT_HEAD";
  const staff = role !== "CITIZEN";
  const { data, error, reload } = useAsync(() => listComplaints());
  const [params, setParams] = useSearchParams();
  const view = VIEWS[params.get("view") || ""] ? params.get("view")! : "all";
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState(role === "OFFICER" ? "priority" : "newest");
  const [limit, setLimit] = useState(PAGE);
  const [showMap, setShowMap] = useState(false);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    const found = (data || []).filter((c) => VIEWS[view][1](c) && (!q || `#${c.id} ${c.title} ${c.category}`.toLowerCase().includes(q)));
    if (sort === "priority") found.sort((a, b) => (RANK[b.priority || ""] ?? -1) - (RANK[a.priority || ""] ?? -1) || (b.priority_score || 0) - (a.priority_score || 0));
    else if (sort === "risk") found.sort((a, b) => (b.breach_risk ?? -1) - (a.breach_risk ?? -1));
    else found.sort((a, b) => b.id - a.id);
    return found;
  }, [data, view, query, sort]);

  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const base = role === "OFFICER" ? "/officer/complaints" : "/complaints";
  const report = <Link to="/complaints/new" className="btn-primary"><PlusCircle className="h-4 w-4" /> Report an issue</Link>;
  const views = Object.entries(VIEWS).filter(([k]) => staff || !["waiting", "critical"].includes(k)).filter(([k]) => k !== "waiting" || manager);

  return (
    <>
      <PageHeader title={HEADING[role][0]} description={HEADING[role][1]}
        actions={role === "CITIZEN" ? report : manager ? <button className="btn-secondary" aria-expanded={showMap} onClick={() => setShowMap(!showMap)}>{showMap ? "Hide map" : "Show map"}</button> : undefined} />
      {showMap && <MapCard />}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div role="group" aria-label="Filter by status" className="flex max-w-full gap-1 overflow-x-auto rounded-xl border border-line bg-surface p-1">
          {views.map(([key, [label, match]]) => (
            <button key={key} aria-pressed={view === key} onClick={() => { setParams(key === "all" ? {} : { view: key }, { replace: true }); setLimit(PAGE); }}
              className={`min-h-[34px] whitespace-nowrap rounded-lg px-3 text-[13px] font-medium transition-colors ${view === key ? "bg-solid text-white" : "text-muted hover:bg-raised hover:text-ink"}`}>
              {label} <span className="tabular-nums">{data.filter(match).length}</span>
            </button>
          ))}
        </div>
        <div className="relative min-w-[200px] flex-1">
          <Search aria-hidden className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted" />
          <input type="search" aria-label="Search complaints" placeholder="Search title, category or number" className="input pl-9" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <select aria-label="Sort by" className="input w-auto" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="newest">Newest first</option><option value="priority">Highest priority</option>{staff && <option value="risk">Highest deadline risk</option>}
        </select>
      </div>

      <div className="card !p-0">
        {rows.length === 0 ? (
          data.length === 0
            ? <EmptyState title={role === "CITIZEN" ? "You have not reported anything yet" : "No complaints yet"} action={role === "CITIZEN" ? report : undefined} />
            : <EmptyState title="No complaints match" description="Try another filter or search." />
        ) : (
          <table className="w-full text-sm">
            <caption className="sr-only">{HEADING[role][0]}</caption>
            <thead className="hidden border-b border-line text-left text-[13px] text-muted md:table-header-group">
              <tr>{["Complaint", "Reported", "Priority", ...(staff ? ["Deadline risk"] : []), "Status"].map((h) => <th key={h} scope="col" className="px-5 py-3 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.slice(0, limit).map((c) => (
                <tr key={c.id} className="relative flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-4 transition-colors hover:bg-raised/60 md:table-row md:p-0">
                  <td className="w-full md:w-auto md:px-5 md:py-3.5">
                    <Link to={`${base}/${c.id}`} className="break-words font-medium text-ink after:absolute after:inset-0 hover:text-brand">{c.title}</Link>
                    <span className="mt-0.5 block text-[13px] text-muted">#{c.id}, {c.category}</span>
                  </td>
                  <td className="whitespace-nowrap text-muted md:px-5">{formatDate(c.created_at)}</td>
                  <td className="md:px-5"><PriorityBadge priority={c.priority} /></td>
                  {staff && <td className="md:px-5"><RiskBadge risk={c.breach_risk} method={c.breach_risk_method} /></td>}
                  <td className="md:px-5"><StatusBadge status={c.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {rows.length > 0 && (
        <div className="mt-4 flex items-center justify-between text-sm text-muted">
          <p role="status">Showing {Math.min(limit, rows.length)} of {rows.length}</p>
          {limit < rows.length && <button className="btn-secondary" onClick={() => setLimit(limit + PAGE)}>Show more</button>}
        </div>
      )}
    </>
  );
};

export const MapCard: React.FC = () => {
  const { data, error, reload } = useAsync<any[]>(() => getAnalytics("locations"));
  return (
    <Card title="Where complaints come from" description="The newest 1,000 complaints with a location." className="mb-6">
      {error ? <ErrorState message={error} onRetry={reload} /> : !data ? <div className="skeleton h-[420px]" /> : (
        <Suspense fallback={<div className="skeleton h-[420px]" />}><HeatMap points={data} /></Suspense>
      )}
    </Card>
  );
};
