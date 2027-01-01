import React from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, EmptyState } from "./ui";

export interface Datum { name: string; value: number }
export const toData = (o: Record<string, number>, label: (k: string) => string = (k) => k): Datum[] =>
  Object.entries(o).map(([k, value]) => ({ name: label(k), value }));

const tick = { fill: "rgb(var(--muted))", fontSize: 12 };
const tooltip = {
  contentStyle: { background: "rgb(var(--surface))", border: "1px solid rgb(var(--line))", borderRadius: 12, fontSize: 13, color: "rgb(var(--ink))" },
  itemStyle: { color: "rgb(var(--ink))" }, labelStyle: { color: "rgb(var(--muted))" },
};

/** One measure, so one colour: length carries the value. Every chart also has a table view. */
export const ChartCard: React.FC<{ title: string; description?: string; data: Datum[]; kind?: "bars" | "line"; sort?: boolean; className?: string }> = ({ title, description, data, kind = "bars", sort = true, className }) => {
  const rows = kind === "bars" && sort ? [...data].sort((a, b) => b.value - a.value) : data;
  return (
    <Card title={title} description={description} className={className}>
      {rows.every((d) => d.value === 0) ? <EmptyState title="No data yet" /> : (
        <>
          <div aria-hidden>
            {kind === "bars" || rows.length < 2 ? (
              <ResponsiveContainer width="100%" height={Math.max(120, rows.length * 36)}>
                <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 36, top: 0, bottom: 0 }} barSize={16}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="name" width={148} tick={tick} axisLine={false} tickLine={false} interval={0} />
                  <Tooltip {...tooltip} cursor={{ fill: "rgb(var(--raised))" }} formatter={(v) => [v, "Complaints"]} />
                  <Bar dataKey="value" fill="rgb(var(--chart))" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                    <LabelList dataKey="value" position="right" fill="rgb(var(--ink))" fontSize={12} />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={rows} margin={{ left: -16, right: 16, top: 8, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke="rgb(var(--line))" />
                  <XAxis dataKey="name" tick={tick} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={tick} axisLine={false} tickLine={false} />
                  <Tooltip {...tooltip} cursor={{ stroke: "rgb(var(--muted))" }} formatter={(v) => [v, "Complaints"]} />
                  <Line type="linear" dataKey="value" stroke="rgb(var(--chart))" strokeWidth={2} dot={{ r: 4, fill: "rgb(var(--chart))", strokeWidth: 0 }} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
          <details className="mt-3 text-[13px]">
            <summary className="w-fit cursor-pointer rounded text-muted hover:text-ink">View as table</summary>
            <table className="mt-2 w-full max-w-sm"><caption className="sr-only">{title}</caption>
              <tbody>{rows.map((d) => <tr key={d.name} className="border-b border-line last:border-0"><th scope="row" className="py-1.5 text-left font-normal">{d.name}</th><td className="text-right tabular-nums">{d.value}</td></tr>)}</tbody>
            </table>
          </details>
        </>
      )}
    </Card>
  );
};
