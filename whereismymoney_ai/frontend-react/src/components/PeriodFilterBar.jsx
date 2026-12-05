import React from 'react';
import { Calendar } from 'lucide-react';

const PERIODS = [
  { id: 'all', label: 'All time' },
  { id: 'this_month', label: 'This month' },
  { id: 'last_month', label: 'Last month' },
  { id: 'last_3_months', label: 'Last 3 months' },
  { id: 'last_6_months', label: 'Last 6 months' },
  { id: 'custom', label: 'Custom range' },
];

export function PeriodFilterBar({
  period,
  onPeriodChange,
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
}) {
  return (
    <div className="fintech-card flex flex-col gap-3 p-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400">
          <Calendar className="h-3.5 w-3.5 text-blue-400" /> Period:
        </span>
        {PERIODS.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => onPeriodChange(p.id)}
            className={`rounded-xl px-3 py-1.5 text-xs font-medium transition ${
              period === p.id
                ? 'bg-blue-600 text-white shadow-sm shadow-blue-950/60'
                : 'bg-surface text-slate-300 hover:bg-elevated hover:text-white'
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      {period === 'custom' && (
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={startDate}
            onChange={(e) => onStartDateChange(e.target.value)}
            className="fintech-input w-auto py-1.5 text-xs"
            aria-label="Start date"
          />
          <span className="text-xs text-slate-500">to</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => onEndDateChange(e.target.value)}
            className="fintech-input w-auto py-1.5 text-xs"
            aria-label="End date"
          />
        </div>
      )}
    </div>
  );
}
