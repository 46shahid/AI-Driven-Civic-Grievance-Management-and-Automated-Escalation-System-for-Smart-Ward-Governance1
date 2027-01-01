import React, { useState } from "react";
import { listSettings, updateSetting } from "../../services/admin";
import { apiErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { useAsync } from "../../hooks/useAsync";
import { Badge } from "../../components/StatusBadge";
import { Card, ErrorState, Field, PageHeader, Skeleton } from "../../components/ui";

const GROUPS: [string, string, [key: string, label: string, hint?: string][]][] = [
  ["Deadlines", "Hours allowed. Changes apply to new deadlines.", [
    ["ACKNOWLEDGEMENT_DEADLINE_HOURS", "Acknowledge an assignment"], ["CRITICAL_RESOLUTION_HOURS", "Resolve: critical"], ["HIGH_RESOLUTION_HOURS", "Resolve: high"],
    ["MEDIUM_RESOLUTION_HOURS", "Resolve: medium"], ["LOW_RESOLUTION_HOURS", "Resolve: low"], ["SCHEDULER_INTERVAL_MINUTES", "Check for missed deadlines every", "Minutes"],
  ]],
  ["Early warning", "Tell the department head when a new complaint is likely to be late.", [
    ["PREDICTIVE_ESCALATION_ENABLED", "Early warnings"], ["PREDICTIVE_ESCALATION_THRESHOLD", "Warn from this risk", "0 to 1"],
  ]],
  ["Duplicate check", "Both limits must be met.", [
    ["TEXT_SIMILARITY_THRESHOLD", "Lowest text similarity", "0 to 1"], ["DUPLICATE_RADIUS_METERS", "Largest distance", "Metres"],
  ]],
  ["Priority score", "Most points each factor can add. They should total 100.", [
    ["WEIGHT_SEVERITY", "Severity"], ["WEIGHT_SAFETY", "Safety"], ["WEIGHT_LOCATION", "Location"], ["WEIGHT_RECURRENCE", "Repeat reports"], ["WEIGHT_URGENCY", "Urgency"],
  ]],
];

export const SettingsPage: React.FC = () => {
  const { data, error, reload } = useAsync(listSettings);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [failed, setFailed] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <Skeleton />;
  const saved = Object.fromEntries(data.map((s) => [s.key, s.value]));
  const changed = Object.keys(draft).filter((k) => draft[k] !== saved[k]);

  const save = async (keys: string[]) => {
    setBusy(true);
    const errors: Record<string, string> = {};
    for (const k of keys) {
      try { await updateSetting(k, draft[k]); } catch (err) { errors[k] = apiErrorMessage(err); }
    }
    setFailed(errors);
    await reload();
    setBusy(false);
    const n = Object.keys(errors).length;
    showToast(n ? `${n} ${n === 1 ? "setting was" : "settings were"} not saved` : "Settings saved", n ? "error" : "success");
  };

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="System settings" />
      <div className="space-y-6">
        {GROUPS.map(([title, description, fields]) => {
          const dirty = fields.map(([k]) => k).filter((k) => changed.includes(k));
          return (
            <Card key={title} title={title} description={description}>
              <form onSubmit={(e) => { e.preventDefault(); void save(dirty); }}>
                <div className="grid gap-5 sm:grid-cols-2">
                  {fields.filter(([k]) => k in saved).map(([key, label, hint]) => {
                    const value = draft[key] ?? saved[key];
                    const set = (v: string) => setDraft({ ...draft, [key]: v });
                    return (
                      <Field key={key} label={label} hint={hint} error={failed[key]}>
                        {key === "PREDICTIVE_ESCALATION_ENABLED"
                          ? <select className="input" value={value} onChange={(e) => set(e.target.value)}><option value="true">On</option><option value="false">Off</option></select>
                          : <input className="input tabular-nums" type="number" step="any" min="0" required value={value} onChange={(e) => set(e.target.value)} />}
                      </Field>
                    );
                  })}
                </div>
                <button type="submit" className="btn-primary mt-6" disabled={busy || dirty.length === 0}>Save changes</button>
              </form>
            </Card>
          );
        })}
        <Card title="AI mode" description="Set by AI_MODE in backend/.env. Needs a restart." action={<Badge tone={saved.AI_MODE === "live" ? "good" : "neutral"}>{saved.AI_MODE === "live" ? "Live" : "Demo"}</Badge>}>
          <p className="text-sm text-muted">{saved.AI_MODE === "live" ? "Suggestions come from the configured AI model. If it fails, keyword rules are used." : "Suggestions come from keyword rules. Photos are stored but not examined."}</p>
        </Card>
      </div>
    </div>
  );
};
