import React, { useEffect, useId, useRef } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Inbox, RotateCw } from "lucide-react";

export const PageHeader: React.FC<{ title: string; description?: string; actions?: React.ReactNode }> = ({ title, description, actions }) => (
  <header className="mb-6 flex flex-wrap items-end justify-between gap-4 sm:mb-8">
    <div className="min-w-0">
      <h1 className="text-2xl font-semibold sm:text-[28px]">{title}</h1>
      {description && <p className="mt-1.5 max-w-2xl text-sm text-muted">{description}</p>}
    </div>
    {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
  </header>
);

export const Card: React.FC<{ title?: string; description?: React.ReactNode; action?: React.ReactNode; className?: string; children: React.ReactNode }> = ({ title, description, action, className = "", children }) => (
  <section className={`card min-w-0 ${className}`}>
    {(title || action) && (
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          {title && <h2 className="card-title">{title}</h2>}
          {description && <p className="mt-1 text-[13px] text-muted">{description}</p>}
        </div>
        {action}
      </div>
    )}
    {children}
  </section>
);

export const StatCard: React.FC<{ label: string; value: string | number; icon: React.ReactNode; tone?: "brand" | "good" | "warn" | "bad"; to?: string }> = ({ label, value, icon, tone = "brand", to }) => {
  const tones = { brand: "bg-brand/10 text-brand", good: "bg-good/10 text-good", warn: "bg-warn/10 text-warn", bad: "bg-bad/10 text-bad" };
  const body = (
    <>
      <span aria-hidden className={`mb-4 inline-flex h-9 w-9 items-center justify-center rounded-xl ${tones[tone]}`}>{icon}</span>
      <p className="text-[28px] font-semibold leading-none tabular-nums">{value}</p>
      <p className="mt-2 text-[13px] text-muted">{label}</p>
    </>
  );
  return to
    ? <Link to={to} className="card block transition duration-200 hover:-translate-y-0.5 hover:border-brand/40">{body}</Link>
    : <div className="card">{body}</div>;
};

export const EmptyState: React.FC<{ title: string; description?: string; action?: React.ReactNode; icon?: React.ReactNode }> = ({ title, description, action, icon }) => (
  <div className="flex flex-col items-center px-4 py-12 text-center">
    <span aria-hidden className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-line bg-raised text-muted">{icon || <Inbox className="h-5 w-5" />}</span>
    <p className="font-medium">{title}</p>
    {description && <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>}
    {action && <div className="mt-5">{action}</div>}
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div role="alert" className="card flex flex-col items-center py-12 text-center">
    <AlertCircle aria-hidden className="mb-3 h-7 w-7 text-bad" />
    <p className="font-medium">This could not be loaded</p>
    <p className="mt-1 max-w-md text-sm text-muted">{message}</p>
    {onRetry && <button className="btn-secondary mt-5" onClick={onRetry}><RotateCw className="h-4 w-4" /> Try again</button>}
  </div>
);

export const Skeleton: React.FC<{ variant?: "cards" | "table" | "detail" }> = ({ variant = "table" }) => (
  <div role="status" className="space-y-6">
    <span className="sr-only">Loading</span>
    <div className="skeleton h-8 w-56" />
    {variant === "cards" && <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-36 rounded-2xl" />)}</div>}
    {variant === "detail"
      ? <div className="grid gap-6 lg:grid-cols-3"><div className="skeleton h-96 rounded-2xl lg:col-span-2" /><div className="skeleton h-64 rounded-2xl" /></div>
      : <div className="card space-y-4">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="skeleton h-6" style={{ width: `${95 - i * 9}%` }} />)}</div>}
  </div>
);

/** Label, control, hint and error, linked for screen readers. */
export const Field: React.FC<{ label: string; hint?: string; error?: string; className?: string; children: React.ReactElement }> = ({ label, hint, error, className = "", children }) => {
  const id = useId();
  const note = error || hint;
  return (
    <div className={className}>
      <label className="label" htmlFor={id}>{label}</label>
      {React.cloneElement(children, { id, "aria-describedby": note ? `${id}-note` : undefined, "aria-invalid": error ? true : undefined })}
      {note && <p id={`${id}-note`} className={`mt-1.5 text-[13px] ${error ? "text-bad" : "text-muted"}`}>{note}</p>}
    </div>
  );
};

/** Native dialog: focus trap, Escape and background inertness come from the browser. */
export const ConfirmDialog: React.FC<{ open: boolean; title: string; children: React.ReactNode; confirmLabel: string; busy?: boolean; onConfirm: () => void; onClose: () => void }> = ({ open, title, children, confirmLabel, busy, onConfirm, onClose }) => {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current;
    if (open && d && !d.open) d.showModal();
    if (!open && d?.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby={id} onClose={onClose} className="w-[calc(100%-2rem)] max-w-md rounded-2xl border border-line bg-surface p-6 text-ink shadow-pop backdrop:bg-navy/60 backdrop:backdrop-blur-sm">
      <h2 id={id} className="text-lg font-semibold">{title}</h2>
      <div className="mt-2 text-sm text-muted">{children}</div>
      <div className="mt-6 flex justify-end gap-2">
        <button className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
        <button className="btn-danger" onClick={onConfirm} disabled={busy}>{confirmLabel}</button>
      </div>
    </dialog>
  );
};

export const Logo: React.FC<{ light?: boolean; compact?: boolean }> = ({ light, compact }) => (
  <span className="inline-flex items-center gap-2.5">
    <img src="/favicon.svg" alt="" className="h-8 w-8" />
    <span className={compact ? "sr-only" : `text-lg font-semibold tracking-tight ${light ? "text-white" : "text-ink"}`}>CivicAI</span>
  </span>
);
