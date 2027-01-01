import React from "react";
import { humanize } from "../utils/format";

const TONE = {
  neutral: "bg-raised text-muted", brand: "bg-brand/10 text-brand", info: "bg-info/10 text-info",
  good: "bg-good/10 text-good", warn: "bg-warn/10 text-warn", bad: "bg-bad/10 text-bad",
};
export type Tone = keyof typeof TONE;

export const Badge: React.FC<{ tone?: Tone; title?: string; children: React.ReactNode }> = ({ tone = "neutral", title, children }) => (
  <span title={title} className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-medium ${TONE[tone]}`}>
    <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-current" />{children}
  </span>
);

const STATUS: Record<string, Tone> = {
  SUBMITTED: "neutral", AI_ANALYZED: "neutral", ASSIGNED: "brand", ACKNOWLEDGED: "info", IN_PROGRESS: "warn",
  RESOLVED: "good", CLOSED: "neutral", ESCALATED: "bad", REJECTED: "bad", OPEN: "bad",
};
const LABEL: Record<string, string> = { AI_ANALYZED: "Needs officer", SUBMITTED: "Needs officer" };
export const StatusBadge: React.FC<{ status: string }> = ({ status }) => <Badge tone={STATUS[status]}>{LABEL[status] || humanize(status)}</Badge>;

const PRIORITY: Record<string, Tone> = { LOW: "neutral", MEDIUM: "info", HIGH: "warn", CRITICAL: "bad" };
export const PriorityBadge: React.FC<{ priority: string | null }> = ({ priority }) =>
  priority ? <Badge tone={PRIORITY[priority]}>{humanize(priority)}</Badge> : <span className="text-xs text-muted">Pending</span>;

/** Predicted probability that the complaint misses its service-level target. */
export const RiskBadge: React.FC<{ risk?: number | null; method?: string | null }> = ({ risk, method }) => {
  if (risk === null || risk === undefined) return <span className="text-xs text-muted">Not scored</span>;
  return (
    <Badge tone={risk >= 0.7 ? "bad" : risk >= 0.4 ? "warn" : "good"} title={`Predicted chance of missing the deadline${method ? ` (${method})` : ""}`}>
      {Math.round(risk * 100)}% risk
    </Badge>
  );
};
