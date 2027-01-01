import React, { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, XCircle, Info, X } from "lucide-react";

type ToastType = "success" | "error" | "info";
interface Toast { id: number; type: ToastType; message: string; }
const ToastContext = createContext<{ showToast: (message: string, type?: ToastType) => void } | undefined>(undefined);
const ICON = {
  success: <CheckCircle2 aria-hidden className="h-5 w-5 shrink-0 text-good" />,
  error: <XCircle aria-hidden className="h-5 w-5 shrink-0 text-bad" />,
  info: <Info aria-hidden className="h-5 w-5 shrink-0 text-brand" />,
};

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const remove = useCallback((id: number) => setToasts((prev) => prev.filter((t) => t.id !== id)), []);
  const showToast = useCallback((message: string, type: ToastType = "info") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => remove(id), type === "error" ? 8000 : 4500);
  }, [remove]);

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div aria-live="polite" role="status" className="pointer-events-none fixed inset-x-4 bottom-4 z-[60] flex flex-col gap-2 sm:left-auto sm:w-96">
        {toasts.map((t) => (
          <div key={t.id} className="pointer-events-auto flex animate-rise items-start gap-3 rounded-xl border border-line bg-surface p-4 shadow-pop">
            {ICON[t.type]}
            <p className="flex-1 text-sm">{t.message}</p>
            <button onClick={() => remove(t.id)} aria-label="Dismiss message" className="rounded text-muted hover:text-ink"><X className="h-4 w-4" /></button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}
