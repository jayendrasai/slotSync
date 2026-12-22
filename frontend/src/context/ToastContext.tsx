import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';

export type ToastVariant = 'info' | 'success' | 'warning' | 'error';

export interface ToastItem {
  id: string;
  title: string;
  message: string;
  variant: ToastVariant;
  durationMs?: number;
  actionLabel?: string;
  onAction?: () => void;
}

interface ToastContextValue {
  pushToast: (toast: Omit<ToastItem, 'id'>) => void;
  dismissToast: (id: string) => void;
  history: ToastItem[];
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [history, setHistory] = useState<ToastItem[]>([]);
  const pausedIds = useRef<Set<string>>(new Set());
  const timers = useRef<Map<string, number>>(new Map());

  const dismissToast = useCallback((id: string) => {
    const t = timers.current.get(id);
    if (t !== undefined) {
      window.clearTimeout(t);
      timers.current.delete(id);
    }
    pausedIds.current.delete(id);
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const scheduleAutoDismiss = useCallback(
    (id: string, durationMs: number) => {
      if (durationMs <= 0) return;
      const existing = timers.current.get(id);
      if (existing !== undefined) window.clearTimeout(existing);
      const timer = window.setTimeout(() => {
        if (!pausedIds.current.has(id)) {
          dismissToast(id);
        }
      }, durationMs);
      timers.current.set(id, timer);
    },
    [dismissToast]
  );

  const pushToast = useCallback(
    (toast: Omit<ToastItem, 'id'>) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const entry: ToastItem = { ...toast, id };
      setToasts((prev) => [...prev.slice(-4), entry]);
      setHistory((prev) => [entry, ...prev.slice(0, 19)]);
      if (toast.durationMs !== 0) {
        scheduleAutoDismiss(id, toast.durationMs ?? (toast.variant === 'warning' || toast.variant === 'error' ? 9000 : 5500));
      }
    },
    [scheduleAutoDismiss]
  );

  useEffect(() => {
    return () => {
      timers.current.forEach((t) => window.clearTimeout(t));
      timers.current.clear();
    };
  }, []);

  const iconFor = (variant: ToastVariant) => {
    switch (variant) {
      case 'success':
        return <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0" aria-hidden="true" />;
      case 'warning':
        return <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0" aria-hidden="true" />;
      case 'error':
        return <XCircle className="h-5 w-5 text-red-600 shrink-0" aria-hidden="true" />;
      default:
        return <Info className="h-5 w-5 text-civic-500 shrink-0" aria-hidden="true" />;
    }
  };

  const borderFor = (variant: ToastVariant) => {
    switch (variant) {
      case 'success':
        return 'border-emerald-200 bg-white';
      case 'warning':
        return 'border-amber-300 bg-amber-50/95';
      case 'error':
        return 'border-red-200 bg-red-50/95';
      default:
        return 'border-slate-200 bg-white';
    }
  };

  return (
    <ToastContext.Provider value={{ pushToast, dismissToast, history }}>
      {children}
      {/* Accessible persistent notification region */}
      <div
        role="region"
        aria-label="Notifications"
        className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2.5"
      >
        <div aria-live="polite" className="flex flex-col gap-2.5">
          {toasts.map((toast) => (
            <div
              key={toast.id}
              onMouseEnter={() => pausedIds.current.add(toast.id)}
              onMouseLeave={() => {
                pausedIds.current.delete(toast.id);
                if (toast.durationMs !== 0) scheduleAutoDismiss(toast.id, 3000);
              }}
              onFocus={() => pausedIds.current.add(toast.id)}
              onBlur={() => {
                pausedIds.current.delete(toast.id);
                if (toast.durationMs !== 0) scheduleAutoDismiss(toast.id, 3000);
              }}
              className={`pointer-events-auto flex items-start gap-3 rounded-xl border p-3.5 shadow-lg transition-all ${borderFor(toast.variant)}`}
            >
              {iconFor(toast.variant)}
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-slate-900">{toast.title}</p>
                <p className="mt-0.5 break-words text-xs leading-relaxed text-slate-700">{toast.message}</p>
                {toast.actionLabel && toast.onAction && (
                  <button
                    type="button"
                    onClick={() => {
                      toast.onAction?.();
                      dismissToast(toast.id);
                    }}
                    className="mt-2 inline-flex items-center rounded-lg bg-civic-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-civic-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-civic-700"
                  >
                    {toast.actionLabel}
                  </button>
                )}
              </div>
              <button
                type="button"
                aria-label="Dismiss notification"
                onClick={() => dismissToast(toast.id)}
                className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
