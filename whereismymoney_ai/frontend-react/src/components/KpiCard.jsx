import React from 'react';

export function KpiCard({ title, value, subtitle, delta, deltaTone = 'neutral', icon: Icon, iconTone = 'blue' }) {
  const iconColors = {
    blue: 'border-blue-500/30 bg-blue-500/10 text-blue-400',
    emerald: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400',
    rose: 'border-rose-500/30 bg-rose-500/10 text-rose-400',
    amber: 'border-amber-500/30 bg-amber-500/10 text-amber-400',
    violet: 'border-violet-500/30 bg-violet-500/10 text-violet-400',
  };
  const deltaColors = {
    positive: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    negative: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    warning: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    neutral: 'bg-slate-800 text-slate-300 border-border',
  };

  return (
    <div className="fintech-card flex flex-col justify-between p-5 hover:border-slate-600/80">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-2 font-mono text-2xl font-bold tracking-tight text-slate-50">{value}</p>
        </div>
        {Icon && (
          <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${iconColors[iconTone] || iconColors.blue}`}>
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
      {(delta || subtitle) && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {delta && (
            <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${deltaColors[deltaTone] || deltaColors.neutral}`}>
              {delta}
            </span>
          )}
          {subtitle && <span className="text-xs text-slate-400">{subtitle}</span>}
        </div>
      )}
    </div>
  );
}
