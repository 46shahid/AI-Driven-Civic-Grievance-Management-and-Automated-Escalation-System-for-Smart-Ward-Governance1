import React from "react";
import { AlertTriangle, ArrowUpRight, Check, CheckCircle2, RotateCcw, BadgeCheck } from "lucide-react";
import type { ComplaintDetail } from "../types";
import { formatDateTime, humanize } from "../utils/format";

type Event = ComplaintDetail["timeline"][number];

function look(status: string): [React.ElementType, string] {
  if (status.includes("DEADLINE")) return [AlertTriangle, "border-warn/40 bg-warn/10 text-warn"];
  if (status.includes("ESCALATED")) return [ArrowUpRight, "border-bad/40 bg-bad/10 text-bad"];
  if (status.includes("REOPENED")) return [RotateCcw, "border-warn/40 bg-warn/10 text-warn"];
  if (status.includes("ASSIGNED") || status.includes("ACKNOWLEDGED")) return [BadgeCheck, "border-brand/30 bg-brand/10 text-brand"];
  if (status.includes("RESOLVED") || status.includes("CLOSED")) return [CheckCircle2, "border-good/40 bg-good/10 text-good"];
  return [Check, "border-line bg-raised text-muted"];
}

/** Newest first. */
export const Timeline: React.FC<{ events: Event[] }> = ({ events }) => {
  if (events.length === 0) return <p className="text-sm text-muted">Nothing has happened yet.</p>;
  return (
    <ol>
      {[...events].reverse().map((e, i) => {
        const [Icon, style] = look(e.status);
        return (
          <li key={i} className="group relative flex gap-4 pb-6 last:pb-0">
            <span aria-hidden className="absolute bottom-0 left-[15px] top-8 w-px bg-line group-last:hidden" />
            <span aria-hidden className={`relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full border ${style}`}><Icon className="h-4 w-4" /></span>
            <div className="min-w-0 pt-1">
              <p className="text-sm font-medium">{humanize(e.status.replace("STATUS_CHANGED_", "").replace("AI_", ""))}</p>
              {e.description && <p className="mt-0.5 break-words text-[13px] text-muted">{e.description}</p>}
              <time className="mt-1 block text-xs text-muted">{formatDateTime(e.created_at)}</time>
            </div>
          </li>
        );
      })}
    </ol>
  );
};

const STEPS = ["Submitted", "Assigned", "Acknowledged", "In progress", "Resolved", "Closed"];

function currentStep({ complaint, assignment }: ComplaintDetail): number {
  if (complaint.status === "CLOSED") return 5;
  if (complaint.status === "RESOLVED") return 4;
  if (!assignment) return 0;
  if (assignment.assignment_status === "IN_PROGRESS") return 3;
  return assignment.acknowledged_at ? 2 : 1;
}

/** Where the complaint is on its way to closure. */
export const ProgressTracker: React.FC<{ detail: ComplaintDetail }> = ({ detail }) => {
  const now = currentStep(detail);
  return (
    <ol aria-label="Complaint progress" className="grid grid-cols-3 gap-x-2 gap-y-5 sm:grid-cols-6">
      {STEPS.map((label, i) => (
        <li key={label} aria-current={i === now ? "step" : undefined}>
          <span aria-hidden className={`mb-2.5 block h-1.5 rounded-full transition-colors ${i <= now ? "bg-solid" : "bg-raised"}`} />
          <span className={`flex items-center gap-1.5 text-[13px] ${i === now ? "font-semibold text-ink" : "text-muted"}`}>
            {i < now && <Check aria-hidden className="h-3.5 w-3.5 text-brand" />}{label}
            <span className="sr-only">{i < now ? " (done)" : i === now ? " (current step)" : " (not reached)"}</span>
          </span>
        </li>
      ))}
    </ol>
  );
};
