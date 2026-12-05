import React, { createContext, useCallback, useContext, useState } from 'react';
import { CheckCircle2, AlertTriangle, Info, XCircle, X } from 'lucide-react';

const ToastContext = createContext(null);

const STYLES = {
  success: {
    border: 'border-emerald-500/40 bg-emerald-950/90 text-emerald-100',
    icon: CheckCircle2,
    iconClass: 'text-emerald-400',
  },
  error: {
    border: 'border-rose-500/40 bg-rose-950/90 text-rose-100',
    icon: XCircle,
    iconClass: 'text-rose-400',
  },
  warning: {
    border: 'border-amber-500/40 bg-amber-950/90 text-amber-100',
    icon: AlertTriangle,
    iconClass: 'text-amber-400',
  },
  info: {
    border: 'border-blue-500/40 bg-slate-900/95 text-slate-100',
    icon: Info,
    iconClass: 'text-blue-400',
  },
};

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (type, title, message = '') => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, type, title, message }]);
      setTimeout(() => dismiss(id), 4500);
    },
    [dismiss]
  );

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div className="pointer-events-none fixed bottom-5 right-5 z-50 flex w-full max-w-sm flex-col gap-2.5 px-4 sm:px-0">
        {toasts.map((t) => {
          const cfg = STYLES[t.type] || STYLES.info;
          const Icon = cfg.icon;
          return (
            <div
              key={t.id}
              className={`pointer-events-auto flex items-start gap-3 rounded-2xl border p-4 shadow-2xl backdrop-blur-md transition-all ${cfg.border}`}
            >
              <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${cfg.iconClass}`} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold">{t.title}</p>
                {t.message && <p className="mt-0.5 text-xs opacity-85">{t.message}</p>}
              </div>
              <button
                type="button"
                onClick={() => dismiss(t.id)}
                className="rounded-lg p-1 opacity-70 hover:bg-white/10 hover:opacity-100"
                aria-label="Close notification"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
