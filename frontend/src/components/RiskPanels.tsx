import React, { useState } from "react";
import { Link } from "react-router-dom";
import { getAnalytics, retrainSlaRisk } from "../services/dashboard";
import { getRiskExplanation } from "../services/complaints";
import { apiErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useAsync } from "../hooks/useAsync";
import { humanize } from "../utils/format";
import { RiskBadge, StatusBadge } from "./StatusBadge";
import { Card, EmptyState } from "./ui";

const METHOD: Record<string, string> = {
  "gradient-boosting": "Gradient-boosting model", "type-lookup": "Past late rate of the category", prior: "Starting estimate, not learned yet",
};
const methodName = (m: string) => METHOD[m] || humanize(m.replace(/-/g, "_"));
const pct = (v: number) => `${Math.round(v * 100)}%`;

/** Open complaints ranked by predicted risk of missing the deadline. */
export const SlaRiskPanel: React.FC<{ canRetrain?: boolean }> = ({ canRetrain }) => {
  const { data, error, reload } = useAsync<any>(() => getAnalytics("sla-risk"));
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();
  const title = "Risk of missing the deadline";
  if (error) return <Card title={title}><p role="alert" className="text-sm text-bad">{error}</p></Card>;
  if (!data) return <div className="skeleton h-72 rounded-2xl" />;
  const m = data.model;
  const retrain = async () => {
    setBusy(true);
    try { await retrainSlaRisk(); await reload(); showToast("Model retrained and open complaints scored again", "success"); }
    catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(false); }
  };
  const facts: [string, string][] = [
    ["Method", methodName(m.method)], ["Past complaints used", String(m.labelledComplaints)],
    ["Hold-out ROC AUC", m.holdoutRocAuc === null ? "Not enough data" : String(m.holdoutRocAuc)],
    ["Early warning", data.enabled ? `On from ${pct(data.threshold)}` : "Off"], ["Open above threshold", String(data.openAboveThreshold)],
  ];
  return (
    <Card title={title} description="Open complaints, highest predicted risk first." action={canRetrain && <button className="btn-secondary" disabled={busy} onClick={retrain}>{busy ? "Retraining…" : "Retrain model"}</button>}>
      <dl className="mb-5 grid grid-cols-2 gap-4 rounded-xl bg-raised p-4 sm:grid-cols-5">
        {facts.map(([k, v]) => <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="mt-1 text-sm font-medium">{v}</dd></div>)}
      </dl>
      {data.topOpen.length === 0 ? <EmptyState title="No scored open complaints" /> : (
        <ul className="divide-y divide-line">
          {data.topOpen.slice(0, 10).map((c: any) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
              <div className="min-w-0"><Link className="link break-words text-sm" to={`/complaints/${c.id}`}>{c.title}</Link><p className="text-[13px] text-muted">#{c.id}, {c.category}</p></div>
              <div className="flex gap-2"><StatusBadge status={c.status} /><RiskBadge risk={c.risk} method={methodName(c.method)} /></div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
};

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
/** Model inputs in plain words (see features() in sla_risk_service.py). */
const FACTOR: Record<string, (v: any) => string> = {
  category: (v) => `Category: ${v}`, department: () => "This department's past record", ward: () => "This ward's past record",
  severity: (v) => `Severity: ${["Low", "Medium", "High", "Critical"][v] ?? v}`, safety: (v) => (v ? "Safety risk reported" : "No safety risk reported"),
  priority_score: (v) => `Priority score: ${v}`, hour: (v) => `Reported around ${v}:00 UTC`, dow: (v) => `Reported on a ${DAYS[v] ?? v}`,
  dept_open: (v) => `Open work in the department: ${v}`, cat_recent_7d: (v) => `Same category in the last 7 days: ${v}`,
};

/** Exact Shapley contributions behind one prediction. */
export const RiskExplanation: React.FC<{ complaintId: number }> = ({ complaintId }) => {
  const { data, error } = useAsync(() => getRiskExplanation(complaintId), [complaintId]);
  const title = "Why this risk";
  if (error) return <Card title={title}><p role="alert" className="text-sm text-bad">{error}</p></Card>;
  if (!data) return <div className="skeleton h-40 rounded-2xl" />;
  const rows = data.contributions.filter((c) => Math.abs(c.effect) >= 0.005).slice(0, 6);
  const max = Math.max(...rows.map((c) => Math.abs(c.effect)), 0.01);
  return (
    <Card title={title} action={<RiskBadge risk={data.risk} method={methodName(data.method)} />} description={`${methodName(data.method)}. Chance of missing the deadline, calculated now.`}>
      {rows.length === 0 ? <p className="text-sm text-muted">{data.note}</p> : (
        <>
          <p className="mb-4 text-sm text-muted">An average past complaint scores {pct(data.baseline ?? 0)}. These factors moved this one the most:</p>
          <ul className="space-y-3">
            {rows.map((c) => (
              <li key={c.feature} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 text-sm">
                <span>{FACTOR[c.feature]?.(c.value) ?? `${humanize(c.feature)}: ${c.value}`}</span>
                <span className="tabular-nums">{c.effect > 0 ? "+" : "−"}{(Math.abs(c.effect) * 100).toFixed(1)} points</span>
                <span aria-hidden className="col-span-2 flex h-1.5 rounded-full bg-raised">
                  <span className="flex w-1/2 justify-end">{c.effect < 0 && <span className="rounded-l-full bg-info" style={{ width: pct(-c.effect / max) }} />}</span>
                  <span className="flex w-1/2">{c.effect > 0 && <span className="rounded-r-full bg-bad" style={{ width: pct(c.effect / max) }} />}</span>
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-4 text-[13px] text-muted">This shows what the model relied on, not what caused a delay.</p>
        </>
      )}
    </Card>
  );
};
