import React, { useState } from "react";
import { Link } from "react-router-dom";
import { listAuditLogs } from "../../services/admin";
import { useAsync } from "../../hooks/useAsync";
import { EmptyState, ErrorState, PageHeader, Skeleton } from "../../components/ui";
import { formatDateTime, humanize } from "../../utils/format";

const PAGE = 50;

export const AuditLogsPage: React.FC = () => {
  const { data, error, reload } = useAsync<any[]>(() => listAuditLogs());
  const [query, setQuery] = useState("");
  const [limit, setLimit] = useState(PAGE);
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const q = query.trim().toLowerCase();
  const rows = data.filter((l) => !q || `#${l.complaint_id ?? ""} ${humanize(l.event_type)} ${l.description}`.toLowerCase().includes(q));
  return (
    <>
      <PageHeader title="Audit log" description="What was done, when, and to which complaint." />
      <input type="search" aria-label="Search the audit log" placeholder="Search events" className="input mb-4 max-w-md" value={query} onChange={(e) => { setQuery(e.target.value); setLimit(PAGE); }} />
      <div className="card !p-0">
        {rows.length === 0 ? <EmptyState title={data.length ? "No events match" : "No events yet"} /> : (
          <ul className="divide-y divide-line">
            {rows.slice(0, limit).map((l) => (
              <li key={l.id} className="grid gap-x-6 gap-y-1 px-5 py-3.5 text-sm md:grid-cols-[170px_110px_1fr]">
                <span className="text-muted">{formatDateTime(l.created_at)}</span>
                <span>{l.complaint_id ? <Link className="link" to={`/complaints/${l.complaint_id}`}>#{l.complaint_id}</Link> : <span className="text-muted">System</span>}</span>
                <span className="min-w-0 break-words"><span className="font-medium">{humanize(l.event_type)}</span><span className="block text-muted">{l.description}</span></span>
              </li>
            ))}
          </ul>
        )}
      </div>
      {limit < rows.length && <button className="btn-secondary mt-4" onClick={() => setLimit(limit + PAGE)}>Show more</button>}
    </>
  );
};
