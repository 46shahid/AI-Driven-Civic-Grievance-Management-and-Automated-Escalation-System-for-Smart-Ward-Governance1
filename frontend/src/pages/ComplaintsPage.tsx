import React, { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, PlusCircle, Search } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { listComplaints, type ComplaintView } from "../services/complaints";
import { getAnalytics } from "../services/dashboard";
import { PriorityBadge, RiskBadge, StatusBadge } from "../components/StatusBadge";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";
import { formatDate } from "../utils/format";

const HeatMap = lazy(async () => ({ default: (await import("../components/maps")).HeatMap }));

const VIEWS: Record<ComplaintView, string> = {
  all: "All", open: "Open", waiting: "Needs officer", escalated: "Escalated", critical: "Critical", resolved: "Resolved",
};
const SORTS = { newest: "Newest first", priority: "Highest priority", risk: "Highest deadline risk" };
type Sort = keyof typeof SORTS;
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
  const [showMap, setShowMap] = useState(false);

  // The address holds the view, search, order and page, so Back returns to the same list.
  const [params, setParams] = useSearchParams();
  const view = (params.get("view") || "") in VIEWS ? params.get("view") as ComplaintView : "all";
  const usual: Sort = role === "OFFICER" ? "priority" : "newest";
  const sort = (params.get("sort") || "") in SORTS ? params.get("sort") as Sort : usual;
  const q = (params.get("q") || "").trim().slice(0, 100);
  const page = Math.max(1, Math.min(Math.floor(Number(params.get("page"))) || 1, 100_000));
  const change = (next: Record<string, string>, replace = true) => setParams((old) => {
    const all = new URLSearchParams(old);
    all.delete("page");
    Object.entries(next).forEach(([k, v]) => { if (v) all.set(k, v); else all.delete(k); });
    return all;
  }, { replace });

  const { data, error, loading, reload } = useAsync(
    async () => ({ q, ...(await listComplaints({ view, q, sort, skip: (page - 1) * PAGE, limit: PAGE })) }), [view, q, sort, page], true);
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE)) : 1;

  // Search shortly after the last keystroke. Going back or forward also updates the box.
  const [text, setText] = useState(q);
  const sent = useRef(q);
  useEffect(() => { if (q !== sent.current) { sent.current = q; setText(q); } }, [q]);
  useEffect(() => {
    const wanted = text.trim();
    if (wanted === sent.current) return;
    const timer = setTimeout(() => { sent.current = wanted; change({ q: wanted }); }, 300);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  // The list got shorter since this page was opened: go to the last page there is.
  useEffect(() => {
    if (!loading && data && page > pages) change({ page: pages > 1 ? String(pages) : "" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, data, page, pages]);

  const list = useRef<HTMLDivElement>(null);
  const goTo = (n: number) => {
    change({ page: n > 1 ? String(n) : "" }, false);
    list.current?.focus({ preventScroll: true });
    list.current?.scrollIntoView({ block: "start" });
  };

  if (!data) return error ? <ErrorState message={error} onRetry={reload} /> : <Skeleton />;
  const rows = data.items;
  const first = (page - 1) * PAGE + 1;
  const base = role === "OFFICER" ? "/officer/complaints" : "/complaints";
  const report = <Link to="/complaints/new" className="btn-primary"><PlusCircle className="h-4 w-4" /> Report an issue</Link>;
  const views = (Object.keys(VIEWS) as ComplaintView[]).filter((k) => staff || !["waiting", "critical"].includes(k)).filter((k) => k !== "waiting" || manager);

  return (
    <>
      <PageHeader title={HEADING[role][0]} description={HEADING[role][1]}
        actions={role === "CITIZEN" ? report : manager ? <button className="btn-secondary" aria-expanded={showMap} onClick={() => setShowMap(!showMap)}>{showMap ? "Hide map" : "Show map"}</button> : undefined} />
      {showMap && <MapCard />}
      <div className="mb-4 space-y-3">
        <div role="group" aria-label="Filter by status" className="flex w-fit max-w-full gap-1 overflow-x-auto rounded-xl border border-line bg-surface p-1">
          {views.map((key) => (
            <button key={key} type="button" aria-pressed={view === key} onClick={() => change({ view: key === "all" ? "" : key })}
              className={`min-h-[34px] whitespace-nowrap rounded-lg px-3 text-[13px] font-medium transition-colors ${view === key ? "bg-solid text-white" : "text-muted hover:bg-raised hover:text-ink"}`}>
              {VIEWS[key]} <span className="tabular-nums">{data.counts[key].toLocaleString()}</span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-3">
          <div className="relative min-w-[200px] flex-1">
            <Search aria-hidden className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted" />
            <input type="search" aria-label="Search complaints" placeholder="Search words or a number" maxLength={100} className="input pl-9" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
          <select aria-label="Sort by" className="input w-auto" value={sort} onChange={(e) => change({ sort: e.target.value === usual ? "" : e.target.value })}>
            {(Object.keys(SORTS) as Sort[]).filter((k) => staff || k !== "risk").map((k) => <option key={k} value={k}>{SORTS[k]}</option>)}
          </select>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={reload} />}
      <div ref={list} tabIndex={-1} aria-busy={loading} className={`card scroll-mt-24 !p-0 outline-none transition-opacity ${loading ? "opacity-60" : ""} ${error ? "hidden" : ""}`}>
        {rows.length === 0 ? (
          data.counts.all === 0 && !data.q
            ? <EmptyState title={role === "CITIZEN" ? "You have not reported anything yet" : "No complaints yet"} action={role === "CITIZEN" ? report : undefined} />
            : <EmptyState title="No complaints match" description="Try another filter or search." />
        ) : (
          <table className="w-full text-sm">
            <caption className="sr-only">{HEADING[role][0]}</caption>
            <thead className="hidden border-b border-line text-left text-[13px] text-muted md:table-header-group">
              <tr>{["Complaint", "Reported", "Priority", ...(staff ? ["Deadline risk"] : []), "Status"].map((h) => <th key={h} scope="col" className="px-5 py-3 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((c) => (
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
      {!error && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-muted">
          <output className="tabular-nums">{rows.length > 0 && `Showing ${first.toLocaleString()} to ${(first + rows.length - 1).toLocaleString()} of ${data.total.toLocaleString()}`}</output>
          {pages > 1 && (
            <nav aria-label="Pages" className="flex items-center gap-3">
              <button type="button" className="btn-secondary" disabled={page <= 1} onClick={() => goTo(page - 1)}><ChevronLeft className="h-4 w-4" /> Previous</button>
              <span className="tabular-nums">Page {page.toLocaleString()} of {pages.toLocaleString()}</span>
              <button type="button" className="btn-secondary" disabled={page >= pages} onClick={() => goTo(page + 1)}>Next <ChevronRight className="h-4 w-4" /></button>
            </nav>
          )}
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
