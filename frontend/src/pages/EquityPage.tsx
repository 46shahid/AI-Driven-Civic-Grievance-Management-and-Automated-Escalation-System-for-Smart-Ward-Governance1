import React from "react";
import { getAnalytics } from "../services/dashboard";
import { useAsync } from "../hooks/useAsync";
import { Badge, type Tone } from "../components/StatusBadge";
import { Card, EmptyState, ErrorState, PageHeader, Skeleton } from "../components/ui";

interface Ward {
  wardId: number; wardNumber: string | number; name: string; zone: string | null; weekly: number[]; lastWeek: number; expected: number;
  pValue: number | null; signal: "reporting_drop" | "normal" | "insufficient_data"; finished: number; lateRate: number | null; medianResolutionHours: number | null;
}
interface Equity { wards: Ward[]; lateRateGap: number | null; method: "sustained" | "weekly"; weeksAvailable: number; weeksNeeded: number; weeksOfHistory: number; minExpected: number; minOutcomes: number; alarmP: number }

const SIGNAL: Record<Ward["signal"], [Tone, string]> = {
  reporting_drop: ["warn", "Reports dropped"], normal: ["good", "As expected"], insufficient_data: ["neutral", "Too few reports"],
};
const pct = (v: number) => `${Math.round(v * 100)}%`;

const Spark: React.FC<{ values: number[] }> = ({ values }) => {
  const max = Math.max(...values, 1);
  const label = `Reports per week, oldest first: ${values.join(", ")}`;
  return (
    <span role="img" aria-label={label} title={label} className="inline-flex h-8 items-end gap-[3px]">
      {values.map((v, i) => <span key={i} className={`w-1.5 rounded-sm bg-[rgb(var(--chart))] ${i === values.length - 1 ? "" : "opacity-50"}`} style={{ height: `${Math.max(6, (v / max) * 100)}%` }} />)}
    </span>
  );
};

export const EquityPage: React.FC = () => {
  const { data, error, reload } = useAsync<Equity>(() => getAnalytics("equity"));
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const order = { reporting_drop: 0, normal: 1, insufficient_data: 2 };
  const wards = [...data.wards].sort((a, b) => order[a.signal] - order[b.signal] || (b.lateRate ?? -1) - (a.lateRate ?? -1));
  const drops = wards.filter((w) => w.signal === "reporting_drop").length;
  return (
    <>
      <PageHeader title="Ward equity" description="Is every ward being heard, and served on time?" />
      {wards.length === 0 ? <div className="card"><EmptyState title="No wards set up" description="Wards come from the demo data or the database." /></div> : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2">
            <Card title="Wards where reports dropped"><p className="text-3xl font-semibold tabular-nums">{drops} <span className="text-base font-normal text-muted">of {wards.length}</span></p><p className="mt-2 text-[13px] text-muted">{data.method === "sustained" ? "Recent weeks were" : "Last week was"} well below what the ward's own history and the overall level suggest.</p></Card>
            <Card title="Gap in late rate"><p className="text-3xl font-semibold tabular-nums">{data.lateRateGap === null ? "–" : `${Math.round(data.lateRateGap * 100)} points`}</p><p className="mt-2 text-[13px] text-muted">{data.lateRateGap === null ? `Needs two wards with ${data.minOutcomes} finished complaints each.` : "Between the wards with the highest and lowest share of late complaints."}</p></Card>
          </div>
          <div className="card !p-0">
            <div tabIndex={0} role="region" aria-label="Wards table" className="overflow-x-auto rounded-2xl"> {/* NOSONAR: keyboard users need focus here to scroll the table sideways */}
              <table className="w-full min-w-[760px] text-sm">
                <caption className="sr-only">Reporting and service by ward</caption>
                <thead className="border-b border-line text-left text-[13px] text-muted"><tr>{["Ward", `Last ${data.weeksOfHistory + 1} weeks`, "Last week / expected", "Reporting", "Finished late", "Median time to resolve"].map((h) => <th key={h} scope="col" className="px-5 py-3 font-medium">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-line">
                  {wards.map((w) => (
                    <tr key={w.wardId}>
                      <th scope="row" className="px-5 py-3 text-left font-medium">{w.name}<span className="block text-[13px] font-normal text-muted">{[w.name.includes(String(w.wardNumber)) ? "" : `Ward ${w.wardNumber}`, w.zone].filter(Boolean).join(", ")}</span></th>
                      <td className="px-5"><Spark values={w.weekly} /></td>
                      <td className="px-5 tabular-nums">{w.lastWeek} <span className="text-muted">/ {w.expected}</span></td>
                      <td className="px-5"><Badge tone={SIGNAL[w.signal][0]}>{SIGNAL[w.signal][1]}</Badge></td>
                      <td className="px-5 tabular-nums">{w.lateRate === null ? <span className="text-muted">Too few</span> : <>{pct(w.lateRate)} <span className="text-muted">of {w.finished}</span></>}</td>
                      <td className="px-5 tabular-nums">{w.medianResolutionHours === null ? <span className="text-muted">Too few</span> : `${w.medianResolutionHours} h`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Card title="How to read this" className="mt-6">
            <ul className="list-disc space-y-2 pl-5 text-sm text-muted">
              <li>A drop is a prompt to check, not proof of a problem. Fewer reports can also mean fewer issues.</li>
              <li>A ward without a flag may still have gone quiet, above all a small one. In tests on past data, many drops were missed.</li>
              {data.method === "sustained"
                ? <li>The last one to four weeks are judged together against the 26 weeks before them. "Too few reports" means that even no reports at all would not raise a flag.</li>
                : <li>Only last week is judged, and only when at least {data.minExpected} reports are expected. It is flagged when the chance of so few is below {pct(data.alarmP)}. A method that finds more drops in small wards starts after {data.weeksNeeded} full weeks of complaints; there are {data.weeksAvailable} now.</li>}
              <li>Late rates and times need at least {data.minOutcomes} finished complaints. Differences can also come from the mix of issues in each ward.</li>
            </ul>
          </Card>
        </>
      )}
    </>
  );
};
