import React from 'react';
import { Sparkles, ShieldCheck } from 'lucide-react';

export function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10 text-slate-100">
      <div className="mb-6 flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-indigo-600 text-white shadow-lg shadow-blue-950/60">
          <Sparkles className="h-6 w-6" />
        </div>
        <div>
          <p className="text-lg font-bold tracking-tight text-white">WhereIsMyMoney AI</p>
          <p className="text-xs text-slate-400">Agentic Personal FinTech Suite</p>
        </div>
      </div>

      <div className="fintech-card w-full max-w-md p-6 sm:p-8">
        <div className="mb-6">
          <h1 className="text-xl font-bold text-white">{title}</h1>
          {subtitle && <p className="mt-1 text-xs text-slate-400">{subtitle}</p>}
        </div>

        {children}

        {footer && <div className="mt-6 border-t border-border pt-4 text-center text-xs">{footer}</div>}
      </div>

      <div className="mt-6 flex items-center gap-1.5 text-[11px] text-slate-500">
        <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
        <span>Isolated multi-user workspace · Argon2id + JWT + HttpOnly refresh</span>
      </div>
    </div>
  );
}
