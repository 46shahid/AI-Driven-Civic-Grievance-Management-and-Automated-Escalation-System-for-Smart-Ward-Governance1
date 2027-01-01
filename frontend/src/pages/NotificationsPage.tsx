import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import { listNotifications, markNotificationRead } from "../services/notifications";
import { apiErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useAsync } from "../hooks/useAsync";
import { EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";
import { formatDateTime } from "../utils/format";

export const NotificationsPage: React.FC = () => {
  const { data, error, reload } = useAsync(() => listNotifications());
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const unread = data.filter((n) => !n.is_read);
  const read = async (ids: number[]) => {
    setBusy(true);
    try { await Promise.all(ids.map(markNotificationRead)); await reload(); window.dispatchEvent(new Event("civicai:notifications")); }
    catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(false); }
  };
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Notifications" description={unread.length ? `${unread.length} unread` : "You are up to date."}
        actions={unread.length > 0 && <button className="btn-secondary" disabled={busy} onClick={() => read(unread.map((n) => n.id))}><CheckCheck className="h-4 w-4" /> Mark all as read</button>} />
      <div className="card !p-0">
        {data.length === 0 ? <EmptyState title="No notifications yet" icon={<Bell className="h-5 w-5" />} /> : (
          <ul className="divide-y divide-line">
            {data.map((n) => (
              <li key={n.id} className="flex items-start gap-3 px-5 py-4">
                <span aria-hidden className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${n.is_read ? "bg-transparent" : "bg-solid"}`} />
                <div className="min-w-0 flex-1">
                  <p className={`text-sm ${n.is_read ? "" : "font-semibold"}`}>
                    {n.complaint_id ? <Link className="rounded hover:text-brand hover:underline" to={`/complaints/${n.complaint_id}`} onClick={() => { if (!n.is_read) markNotificationRead(n.id).catch(() => {}); }}>{n.title}</Link> : n.title}
                    {!n.is_read && <span className="sr-only"> (unread)</span>}
                  </p>
                  <p className="mt-0.5 break-words text-sm text-muted">{n.message}</p>
                  <p className="mt-1 text-[13px] text-muted">{formatDateTime(n.created_at)}</p>
                </div>
                {!n.is_read && <button className="btn-icon shrink-0" disabled={busy} onClick={() => read([n.id])} aria-label={`Mark "${n.title}" as read`}><CheckCheck className="h-4 w-4" /></button>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};
