import React, { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, ImagePlus } from "lucide-react";
import { useToast } from "../../context/ToastContext";
import { apiErrorMessage } from "../../services/api";
import { analyzeImage, createComplaint, generateComplaintText, uploadImage } from "../../services/complaints";
import { Card, Field, PageHeader } from "../../components/ui";
import { EmailUpdates } from "../../components/EmailUpdates";
import { PriorityBadge, StatusBadge } from "../../components/StatusBadge";
import type { Complaint } from "../../types";
import { CATEGORIES, humanize } from "../../utils/format";

const LocationPicker = lazy(async () => ({ default: (await import("../../components/maps")).LocationPicker }));
const STEPS = ["Photo", "Description", "Location", "Suggested details", "Suggested text", "Review"];
const START = { lat: 17.385, lon: 78.4867 };

export const NewComplaintPage: React.FC = () => {
  const [step, setStep] = useState(0);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [description, setDescription] = useState("");
  const [place, setPlace] = useState(START);
  const [placed, setPlaced] = useState(false);
  const [address, setAddress] = useState("");
  const [analysis, setAnalysis] = useState<any>(null);
  const [title, setTitle] = useState("");
  const [finalDescription, setFinalDescription] = useState("");
  const [category, setCategory] = useState("");
  const [severity, setSeverity] = useState("MEDIUM");
  const [safetyRisk, setSafetyRisk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState<Complaint | null>(null);
  const { showToast } = useToast();
  const heading = useRef<HTMLHeadingElement>(null);
  const first = useRef(true);

  useEffect(() => { if (first.current) first.current = false; else heading.current?.focus(); }, [step, submitted]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const pick = (file?: File) => {
    if (!file) return;
    setImageFile(file); setImageUrl(null); setPreview(URL.createObjectURL(file));
  };
  const removePhoto = () => { setImageFile(null); setImageUrl(null); setPreview(null); };
  const attempt = async (work: () => Promise<void>) => {
    setBusy(true);
    try { await work(); } catch (err) { showToast(apiErrorMessage(err), "error"); } finally { setBusy(false); }
  };

  const analyse = () => attempt(async () => {
    let url = imageUrl;
    if (imageFile && !url) { url = (await uploadImage(imageFile)).url; setImageUrl(url); }
    const result = await analyzeImage(url || "no-image-provided", description);
    setAnalysis(result);
    setCategory(result.category); setSeverity(result.severity); setSafetyRisk(result.safetyRisk);
    setStep(3);
  });
  const generate = () => attempt(async () => {
    const result = await generateComplaintText(description, category, severity, safetyRisk, address || undefined);
    setTitle(result.title); setFinalDescription(result.description);
    setStep(4);
  });
  const submit = () => attempt(async () => {
    setSubmitted(await createComplaint({
      title, description: finalDescription, category, severity, safety_risk: safetyRisk,
      location: { latitude: place.lat, longitude: place.lon, address: address || undefined }, image_url: imageUrl || undefined,
    }));
  });

  const H = ({ children }: { children: React.ReactNode }) => <h2 ref={heading} tabIndex={-1} className="mb-5 rounded text-lg font-semibold focus-visible:ring-0">{children}</h2>;
  const nav = (label: string, next: () => void, disabled = false) => (
    <div className="mt-8 flex justify-between gap-3 border-t border-line pt-5">
      {step > 0 ? <button type="button" className="btn-secondary" disabled={busy} onClick={() => setStep(step - 1)}>Back</button> : <span />}
      <button type="button" className="btn-primary" disabled={busy || disabled} onClick={next}>{busy ? "Please wait…" : label}</button>
    </div>
  );
  const demo = analysis?.aiMode === "demo";

  if (submitted) {
    const waiting = ["SUBMITTED", "AI_ANALYZED"].includes(submitted.status);
    return (
      <div className="mx-auto max-w-xl">
        <div className="card flex flex-col items-center py-12 text-center">
          <CheckCircle2 aria-hidden className="mb-4 h-10 w-10 text-good" />
          <h1 ref={heading} tabIndex={-1} className="rounded text-2xl font-semibold focus-visible:ring-0">Complaint #{submitted.id} submitted</h1>
          <p className="mt-2 max-w-sm text-sm text-muted">{waiting ? "It is waiting for an officer. You will be notified when one is assigned." : "It has been sent to an officer, who now has a deadline to acknowledge it."}</p>
          <div className="mt-4 flex gap-2"><PriorityBadge priority={submitted.priority} /><StatusBadge status={submitted.status} /></div>
          <div className="mt-8 flex flex-wrap justify-center gap-3"><Link className="btn-primary" to={`/complaints/${submitted.id}`}>Track this complaint</Link><Link className="btn-secondary" to="/complaints">My complaints</Link></div>
        </div>
        <div className="mt-6"><EmailUpdates onlyIfUnconfirmed /></div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Report an issue" />
      <ol aria-label="Steps" className="mb-6 grid grid-cols-6 gap-1.5 sm:gap-2">
        {STEPS.map((label, i) => (
          <li key={label} aria-current={i === step ? "step" : undefined}>
            <span aria-hidden className={`block h-1.5 rounded-full transition-colors ${i <= step ? "bg-solid" : "bg-raised"}`} />
            <span className={`mt-2 hidden text-xs sm:block ${i === step ? "font-semibold text-ink" : "text-muted"}`}>{label}</span>
          </li>
        ))}
      </ol>
      <p className="mb-3 text-[13px] text-muted sm:hidden">Step {step + 1} of {STEPS.length}</p>

      <Card>
        {step === 0 && (
          <>
            <H>Add a photo</H>
            <label className="flex h-64 cursor-pointer flex-col items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed border-line bg-raised/50 text-center transition-colors focus-within:border-brand hover:border-brand/60"
              onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files[0]); }}>
              {preview ? <img src={preview} alt="Preview of the chosen file" className="h-full w-full object-contain" /> : (
                <><ImagePlus aria-hidden className="mb-3 h-8 w-8 text-muted" /><span className="text-sm font-medium">Choose a photo or drop it here</span><span className="mt-1 text-[13px] text-muted">JPG, PNG or WEBP. Optional.</span></>
              )}
              <input type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" aria-label="Photo of the issue" onChange={(e) => pick(e.target.files?.[0])} />
            </label>
            {preview && <button type="button" className="link mt-3 rounded text-sm" onClick={removePhoto}>Remove photo</button>}
            <p className="mt-3 text-[13px] text-muted">Avoid faces and number plates. Staff who handle the complaint can see the photo.</p>
            {nav(preview ? "Next" : "Continue without a photo", () => setStep(1))}
          </>
        )}
        {step === 1 && (
          <>
            <H>Describe the issue</H>
            <Field label="What is wrong?" hint="Say what it is, how big it is, and whether anyone could be hurt.">
              <textarea className="input min-h-[150px]" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="For example: large pothole by the college gate, two-wheelers are swerving around it" />
            </Field>
            {nav("Next", () => setStep(2), description.trim().length < 5)}
          </>
        )}
        {step === 2 && (
          <>
            <H>Mark the place</H>
            <Suspense fallback={<div className="skeleton h-96" />}>
              <LocationPicker latitude={place.lat} longitude={place.lon} onChange={(lat, lon) => { setPlace({ lat, lon }); setPlaced(true); }} />
            </Suspense>
            <Field label="Address or landmark (optional)" className="mt-5"><input className="input" value={address} onChange={(e) => setAddress(e.target.value)} /></Field>
            {nav("Suggest details", analyse, !placed)}
            {!placed && <p className="mt-2 text-right text-[13px] text-muted">Mark the place to continue.</p>}
          </>
        )}
        {step === 3 && analysis && (
          <>
            <H>Suggested details</H>
            <p className="mb-5 rounded-xl bg-raised px-4 py-3 text-sm text-muted">
              {demo ? "Demo mode: these come from keyword rules applied to your text. The photo was not examined." : "An AI model suggested these from your text and photo. It can be wrong, and you can change everything before sending."}
            </p>
            <dl className="grid grid-cols-2 gap-5 text-sm sm:grid-cols-3">
              {([["Category", category], ["Severity", humanize(severity)], ["Safety risk", safetyRisk ? "Yes" : "No"]] as const).map(([k, v]) => <div key={k}><dt className="text-[13px] text-muted">{k}</dt><dd className="mt-1 font-medium">{v}</dd></div>)}
            </dl>
            {!demo && analysis.description && <p className="mt-5 text-sm text-muted">{analysis.description}</p>}
            {nav("Write the complaint", generate)}
          </>
        )}
        {step === 4 && (
          <>
            <H>Suggested text</H>
            <h3 className="font-medium">{title}</h3>
            <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-muted">{finalDescription}</p>
            {nav("Review and edit", () => setStep(5))}
          </>
        )}
        {step === 5 && (
          <>
            <H>Review before sending</H>
            <div className="space-y-5">
              <Field label="Title"><input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
              <Field label="Description"><textarea className="input min-h-[130px]" required value={finalDescription} onChange={(e) => setFinalDescription(e.target.value)} /></Field>
              <div className="grid gap-5 sm:grid-cols-2">
                <Field label="Category"><select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></Field>
                <Field label="Severity"><select className="input" value={severity} onChange={(e) => setSeverity(e.target.value)}>{["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></Field>
              </div>
              <label className="flex w-fit items-center gap-3 text-sm"><input type="checkbox" className="h-5 w-5 accent-indigo-600" checked={safetyRisk} onChange={(e) => setSafetyRisk(e.target.checked)} /> Someone could be hurt</label>
            </div>
            {nav("Submit complaint", submit, title.trim().length < 3 || finalDescription.trim().length < 5)}
          </>
        )}
      </Card>
    </div>
  );
};
