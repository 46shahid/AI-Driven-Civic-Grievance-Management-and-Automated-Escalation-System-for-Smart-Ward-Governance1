import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getAnalytics, retrainSlaRisk } from "../services/dashboard";
import { RiskBadge, StatusBadge } from "./StatusBadge";

/** Open complaints ranked by predicted SLA-breach risk, with the model's status. */
export const SlaRiskPanel: React.FC<{ canRetrain?: boolean; linkBase?: string }> = ({ canRetrain = false, linkBase }) => {
  const [data, setData] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => getAnalytics("sla-risk").then(setData).catch(() => setData(null));
  useEffect(() => { load(); }, []);
  if (!data) return null;
  const m = data.model;
  const retrain = async () => { setBusy(true); try { await retrainSlaRisk(); await load(); } finally { setBusy(false); } };
  return (
    <div className="card lg:col-span-2">
      <div className="flex items-start justify-between gap-4 flex-wrap mb-3">
        <div>
          <h2 className="font-semibold text-slate-800">Predicted SLA-breach risk (open complaints)</h2>
          <p className="text-xs text-slate-500 mt-1">
            Method: <b>{m.method}</b> · learned from {m.labelledComplaints} past complaints
            {m.holdoutRocAuc !== null && <> · hold-out ROC-AUC {m.holdoutRocAuc}</>}
            {" "}· early warning {data.enabled ? `on at ≥ ${Math.round(data.threshold * 100)}%` : "off"}
            {" "}· {data.openAboveThreshold} open above threshold
          </p>
        </div>
        {canRetrain && (
          <button className="btn-secondary text-sm" disabled={busy} onClick={retrain}>{busy ? "Retraining…" : "Retrain model"}</button>
        )}
      </div>
      {data.topOpen.length === 0 ? (
        <p className="text-sm text-slate-500">No open complaints have a risk score yet.</p>
      ) : (
        <table className="w-full text-sm">
          <thead><tr className="text-left text-slate-500 border-b">
            <th className="py-2 px-3">ID</th><th className="py-2 px-3">Title</th><th className="py-2 px-3">Category</th>
            <th className="py-2 px-3">Status</th><th className="py-2 px-3">Risk</th></tr></thead>
          <tbody>
            {data.topOpen.map((c: any) => (
              <tr key={c.id} className="border-b last:border-0">
                <td className="py-2 px-3 text-slate-400">#{c.id}</td>
                <td className="py-2 px-3">{linkBase ? <Link className="text-blue-600 hover:underline" to={`${linkBase}/${c.id}`}>{c.title}</Link> : c.title}</td>
                <td className="py-2 px-3">{c.category}</td>
                <td className="py-2 px-3"><StatusBadge status={c.status} /></td>
                <td className="py-2 px-3"><RiskBadge risk={c.risk} method={c.method} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
};
