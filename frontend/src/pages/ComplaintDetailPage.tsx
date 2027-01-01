import React, { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, PlayCircle, RotateCcw } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useAsync } from "../hooks/useAsync";
import { apiErrorMessage } from "../services/api";
import { acknowledgeComplaint, changeStatus, closeComplaint, getComplaint, reopenComplaint, resolveComplaint, uploadImage, withdrawComplaint } from "../services/complaints";
import { OfficerPicker } from "../components/OfficerPicker";
import { RiskExplanation } from "../components/RiskPanels";
import { Badge, PriorityBadge, StatusBadge, type Tone } from "../components/StatusBadge";
import { ProgressTracker, Timeline } from "../components/Timeline";
import { Card, ConfirmDialog, ErrorState, Field, Skeleton } from "../components/ui";
import { formatDateTime, humanize, isOverdue, timeUntil } from "../utils/format";

const PlaceMap = lazy(async () => ({ default: (await import("../components/maps")).PlaceMap }));
const FINISHED = ["RESOLVED", "CLOSED", "REJECTED"];

const EVIDENCE: Record<string, [Tone, string]> = {
  no_evidence: ["neutral", "No evidence photo"],
  unreadable: ["warn", "Photo could not be checked"],
  same_as_report: ["bad", "Same photo as the original report"],
  reused_evidence: ["bad", "Photo was used for another complaint"],
  no_reuse_found: ["neutral", "No reused photo found"],
};

const Deadline: React.FC<{ label: string; at: string | null; done?: string | null }> = ({ label, at, done }) => (
  <div>
    <dt className="text-[13px] text-muted">{label}</dt>
    <dd className="mt-0.5 text-sm font-medium">
      {done ? `Done ${formatDateTime(done)}` : formatDateTime(at)}
      {!done && at && <span className={`block text-[13px] font-normal ${isOverdue(at) ? "text-bad" : "text-muted"}`}>{timeUntil(at)}</span>}
    </dd>
  </div>
);

export const ComplaintDetailPage: React.FC = () => {
  const id = Number(useParams().id);
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const { data: detail, error, reload } = useAsync(() => getComplaint(id), [id]);
  const [busy, setBusy] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);

  if (error && !detail) return <ErrorState message={error} onRetry={reload} />;
  if (!detail) return <Skeleton variant="detail" />;
  const { complaint, location, priorityAnalysis, assignment, duplicates, escalations, resolution, timeline, images } = detail;

  const run = async (action: () => Promise<unknown>, done: string) => {
    setBusy(true);
    try { await action(); showToast(done, "success"); await reload(); return true; }
    catch (err) { showToast(apiErrorMessage(err), "error"); return false; }
    finally { setBusy(false); }
  };
  const withdraw = async () => {
    setBusy(true);
    try { await withdrawComplaint(id); showToast("Complaint withdrawn", "success"); navigate("/complaints", { replace: true }); }
    catch (err) { showToast(apiErrorMessage(err), "error"); setBusy(false); setWithdrawing(false); }
  };

  const owner = user!.role === "CITIZEN" && user!.id === complaint.citizen_id;
  const manager = user!.role === "ADMIN" || user!.role === "DEPARTMENT_HEAD";
  const finished = FINISHED.includes(complaint.status);
  const mine = user!.role === "OFFICER" && assignment?.assigned_to === user!.id && !finished;
  const likely = duplicates.filter((d) => d.is_potential_duplicate);
  const scores: [string, number][] = priorityAnalysis ? [
    ["Severity", priorityAnalysis.severity_score], ["Safety", priorityAnalysis.safety_score], ["Location", priorityAnalysis.location_score],
    ["Repeat reports", priorityAnalysis.recurrence_score], ["Urgency", priorityAnalysis.urgency_score],
  ] : [];
  const home = user!.role === "CITIZEN" ? "/complaints" : user!.role === "OFFICER" ? "/officer/complaints" : user!.role === "ADMIN" ? "/admin/complaints" : "/head/complaints";

  return (
    <>
      <Link to={home} className="mb-4 inline-flex items-center gap-1.5 rounded text-sm text-muted hover:text-ink"><ArrowLeft className="h-4 w-4" /> Complaints</Link>
      <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="break-words text-2xl font-semibold sm:text-[28px]">{complaint.title}</h1>
          <p className="mt-1.5 text-sm text-muted">#{complaint.id}, reported {formatDateTime(complaint.created_at)}</p>
          <div className="mt-3 flex flex-wrap gap-2"><StatusBadge status={complaint.status} /><PriorityBadge priority={complaint.priority} />{complaint.safety_risk && <Badge tone="warn">Safety risk</Badge>}</div>
        </div>
        {owner && !finished && <button className="btn-secondary" onClick={() => setWithdrawing(true)}>Withdraw</button>}
      </header>
      <ConfirmDialog open={withdrawing} title="Withdraw this complaint?" confirmLabel="Withdraw complaint" busy={busy} onConfirm={withdraw} onClose={() => setWithdrawing(false)}>
        The complaint, its photos and its history are deleted. This cannot be undone.
      </ConfirmDialog>

      {complaint.status !== "REJECTED" && <section aria-label="Progress" className="card mb-6"><ProgressTracker detail={detail} /></section>}

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="min-w-0 space-y-6">
          {mine && assignment && !assignment.acknowledged_at && (
            <Card title="Acknowledge this complaint" description={`Due ${formatDateTime(assignment.acknowledgement_deadline)}, ${timeUntil(assignment.acknowledgement_deadline)}`}>
              <button className="btn-primary" disabled={busy} onClick={() => run(() => acknowledgeComplaint(id), "Complaint acknowledged")}><CheckCircle2 className="h-4 w-4" /> Acknowledge</button>
            </Card>
          )}
          {mine && assignment?.acknowledged_at && ["ACKNOWLEDGED", "ESCALATED"].includes(assignment.assignment_status) && (
            <Card title="Ready to start" description="The resident is told when work begins.">
              <button className="btn-primary" disabled={busy} onClick={() => run(() => changeStatus(id, "IN_PROGRESS", "Officer started work on the complaint."), "Marked as in progress")}><PlayCircle className="h-4 w-4" /> Start work</button>
            </Card>
          )}
          {mine && assignment?.acknowledged_at && ["IN_PROGRESS", "ESCALATED"].includes(assignment.assignment_status) && (
            <ResolveForm busy={busy} onSubmit={(text, file) => run(async () => resolveComplaint(id, text, file ? (await uploadImage(file)).url : undefined), "Complaint resolved")} />
          )}
          {manager && !assignment && ["SUBMITTED", "AI_ANALYZED"].includes(complaint.status) && <OfficerPicker complaintId={id} onDone={reload} />}
          {owner && complaint.status === "RESOLVED" && (
            <ConfirmFix busy={busy} onClose={() => run(() => closeComplaint(id), "Complaint closed")} onReopen={(reason) => run(() => reopenComplaint(id, reason), "Sent back to the officer")} />
          )}

          {resolution && (
            <Card title={finished ? "Resolution" : "Earlier resolution"} description={finished ? formatDateTime(resolution.created_at) : "The resident reported that this did not fix the issue."}
              action={user!.role !== "CITIZEN" && resolution.evidence_check && EVIDENCE[resolution.evidence_check] && <Badge tone={EVIDENCE[resolution.evidence_check][0]}>{EVIDENCE[resolution.evidence_check][1]}</Badge>}>
              <p className="whitespace-pre-line break-words text-sm leading-relaxed">{resolution.description}</p>
              {resolution.evidence_url && <a href={resolution.evidence_url} target="_blank" rel="noreferrer" className="mt-4 block w-fit rounded-xl"><img src={resolution.evidence_url} alt="Evidence from the officer" className="max-h-72 rounded-xl border border-line" /></a>}
              {user!.role !== "CITIZEN" && resolution.evidence_url && <p className="mt-3 text-[13px] text-muted">The photo check only finds reused photos. It does not judge the repair.</p>}
            </Card>
          )}

          <Card title="Description">
            <p className="whitespace-pre-line break-words text-sm leading-relaxed">{complaint.description}</p>
            <dl className="mt-5 flex flex-wrap gap-x-10 gap-y-3 border-t border-line pt-4 text-sm">
              <div><dt className="text-[13px] text-muted">Category</dt><dd className="mt-0.5 font-medium">{complaint.category}</dd></div>
              <div><dt className="text-[13px] text-muted">Severity</dt><dd className="mt-0.5 font-medium">{humanize(complaint.severity)}</dd></div>
            </dl>
            {images.length > 0 && (
              <ul className="mt-5 flex flex-wrap gap-3">
                {images.map((img, i) => <li key={i}><a href={img.storage_url} target="_blank" rel="noreferrer" className="block rounded-xl"><img src={img.storage_url} alt={`The reported issue, ${i + 1} of ${images.length}`} className="h-36 w-36 rounded-xl border border-line object-cover" /></a></li>)}
              </ul>
            )}
          </Card>

          {location && (
            <Card title="Location" description={location.address || undefined}>
              <Suspense fallback={<div className="skeleton h-64" />}><PlaceMap latitude={location.latitude} longitude={location.longitude} /></Suspense>
            </Card>
          )}

          {priorityAnalysis && (
            <Card title="How the priority was set" action={<p className="text-sm text-muted"><span className="text-xl font-semibold tabular-nums text-ink">{priorityAnalysis.final_score}</span> of 100</p>}>
              <ul className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
                {scores.map(([label, score]) => (
                  <li key={label} className="text-sm">
                    <span className="flex justify-between"><span>{label}</span><span className="tabular-nums text-muted">{score}</span></span>
                    <span aria-hidden className="mt-1.5 block h-1.5 rounded-full bg-raised"><span className="block h-full rounded-full bg-[rgb(var(--chart))]" style={{ width: `${Math.min(100, (score / Math.max(1, ...scores.map((s) => s[1]))) * 100)}%` }} /></span>
                  </li>
                ))}
              </ul>
              <p className="mt-4 text-[13px] text-muted">{priorityAnalysis.explanation}</p>
            </Card>
          )}
          {user!.role !== "CITIZEN" && !finished && <RiskExplanation complaintId={id} />}
        </div>

        <div className="min-w-0 space-y-6">
          {assignment && (
            <Card title="Deadlines">
              <dl className="space-y-4">
                <Deadline label="Acknowledge" at={assignment.acknowledgement_deadline} done={assignment.acknowledged_at} />
                {(assignment.resolution_deadline || complaint.resolved_at) && <Deadline label={complaint.status === "ESCALATED" ? "Resolve, new deadline after escalation" : "Resolve"} at={assignment.resolution_deadline} done={complaint.resolved_at} />}
              </dl>
            </Card>
          )}
          {escalations.length > 0 && (
            <Card title="Escalations">
              <ul className="space-y-4">
                {escalations.map((e, i) => <li key={i} className="text-sm"><p className="break-words">{e.reason}</p><p className="mt-1 text-[13px] text-muted">{formatDateTime(e.escalated_at)}, {humanize(e.status).toLowerCase()}</p></li>)}
              </ul>
            </Card>
          )}
          {likely.length > 0 && (
            <Card title="Possible duplicates" description="Similar reports close to this place.">
              <ul className="space-y-3 text-sm">
                {likely.map((d) => <li key={d.similar_complaint_id}>
                  {manager ? <Link className="link" to={`/complaints/${d.similar_complaint_id}`}>Complaint #{d.similar_complaint_id}</Link> : <span className="font-medium">Complaint #{d.similar_complaint_id}</span>}
                  <span className="block text-[13px] text-muted">{Math.round(d.text_similarity * 100)}% similar text, {Math.round(d.distance_meters)} m away</span>
                </li>)}
              </ul>
            </Card>
          )}
          {manager && assignment && !finished && <OfficerPicker complaintId={id} currentOfficerId={assignment.assigned_to} onDone={reload} />}
          <Card title="History"><Timeline events={timeline} /></Card>
        </div>
      </div>
    </>
  );
};

const ResolveForm: React.FC<{ busy: boolean; onSubmit: (text: string, file: File | null) => Promise<boolean> }> = ({ busy, onSubmit }) => {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  return (
    <Card title="Submit the resolution">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); onSubmit(text.trim(), file); }}>
        <Field label="What was done"><textarea className="input min-h-[110px]" required minLength={3} value={text} onChange={(e) => setText(e.target.value)} /></Field>
        <Field label="Photo of the finished work (optional)" hint="JPG, PNG or WEBP. The photo is checked for reuse.">
          <input type="file" accept="image/jpeg,image/png,image/webp" className="input file:mr-3 file:rounded-lg file:border-0 file:bg-raised file:px-3 file:py-1 file:text-sm file:text-ink" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </Field>
        <button type="submit" className="btn-primary" disabled={busy || text.trim().length < 3}>{busy ? "Sending…" : "Mark as resolved"}</button>
      </form>
    </Card>
  );
};

const ConfirmFix: React.FC<{ busy: boolean; onClose: () => void; onReopen: (reason: string) => Promise<boolean> }> = ({ busy, onClose, onReopen }) => {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { if (open) field.current?.focus(); }, [open]);
  return (
    <Card title="Is the issue fixed?" description="Check the place and the officer's evidence first." className="!border-brand/40">
      {!open ? (
        <div className="flex flex-wrap gap-3">
          <button className="btn-primary" onClick={onClose} disabled={busy}><CheckCircle2 className="h-4 w-4" /> Yes, close it</button>
          <button className="btn-secondary" onClick={() => setOpen(true)} disabled={busy}><RotateCcw className="h-4 w-4" /> No, reopen it</button>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); onReopen(reason.trim()); }}>
          <Field label="What is still wrong?" hint="At least 5 characters"><textarea ref={field} required minLength={5} className="input min-h-[90px]" value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
          <div className="flex flex-wrap gap-3">
            <button type="submit" className="btn-primary" disabled={busy || reason.trim().length < 5}>Send back to the officer</button>
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)} disabled={busy}>Cancel</button>
          </div>
        </form>
      )}
    </Card>
  );
};
