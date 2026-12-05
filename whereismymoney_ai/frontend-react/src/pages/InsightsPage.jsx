import React, { useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import { AlertTriangle, CopyCheck, TrendingUp } from 'lucide-react';
import { getSpendingIntelligence } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { formatAxisInr, formatInr } from '../utils/format';
import { PeriodFilterBar } from '../components/PeriodFilterBar';
import { KpiCard } from '../components/KpiCard';
import { CardSkeleton, MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';

export function InsightsPage({ refreshTick }) {
  const [period, setPeriod] = useState('all');
  const [startDate, setStartDate] = useState('2025-01-01');
  const [endDate, setEndDate] = useState(new Date().toISOString().slice(0, 10));

  const { data, loading, error, refresh } = useApiData(
    () => getSpendingIntelligence({ period, startDate, endDate }),
    [period, startDate, endDate, refreshTick]
  );

  const cats = data?.categories || [];
  const comp = data?.month_comparison || {};
  const anomalies = data?.unusual_transactions || [];
  const dups = data?.duplicate_candidates || [];

  return (
    <div className="space-y-6">
      <PeriodFilterBar
        period={period}
        onPeriodChange={setPeriod}
        startDate={startDate}
        endDate={endDate}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
      />

      {error && <ErrorBanner message={error} onRetry={refresh} />}
      {loading && (
        <div className="space-y-6">
          <MetricSkeleton count={4} />
          <CardSkeleton />
          <TableSkeleton />
        </div>
      )}
      {!loading && !error && data && !cats.length && (
        <EmptyState
          title={
            data.period_meta?.anchor_date
              ? 'No expenses in selected range'
              : 'No transactions imported yet'
          }
          description={
            data.period_meta?.anchor_date
              ? `Statement data spans ${data.period_meta.dataset_min_date} to ${data.period_meta.dataset_max_date}, and no expense transactions match this period. Try selecting "All time" or adjusting your custom range.`
              : 'Upload a Paytm Excel statement, CSV, Excel, or PDF statement from the sidebar to unlock real-time dashboards and AI investigations.'
          }
        />
      )}

      {!loading && !error && cats.length > 0 && (
        <>
          {comp.comparable ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <KpiCard
                title={`Previous (${comp.previous_month})`}
                value={formatInr(comp.previous_expense)}
              />
              <KpiCard
                title={`Latest (${comp.current_month})`}
                value={formatInr(comp.current_expense)}
                icon={TrendingUp}
                delta={`${comp.expense_delta >= 0 ? '+' : ''}${formatInr(comp.expense_delta)} (${comp.expense_delta_pct}%)`}
                deltaTone={comp.expense_delta > 0 ? 'negative' : 'positive'}
              />
              <KpiCard
                title="Unusual Flags"
                value={String(anomalies.length)}
                icon={AlertTriangle}
                iconTone="amber"
              />
              <KpiCard
                title="Duplicate Candidates"
                value={String(dups.length)}
                icon={CopyCheck}
                iconTone="violet"
              />
            </div>
          ) : (
            <div className="rounded-xl border border-blue-500/30 bg-blue-950/30 p-4 text-xs text-blue-200">
              {comp.reason || 'Upload at least 2 months of transactions for month-over-month comparison.'}
            </div>
          )}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="fintech-card p-5">
              <h2 className="mb-1 text-base font-semibold text-white">Category Intelligence</h2>
              <p className="mb-4 text-xs text-slate-400">
                Essential vs. Discretionary classification and MoM change
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border text-[11px] uppercase text-slate-400">
                    <tr>
                      <th className="pb-2.5 pr-3">Category</th>
                      <th className="pb-2.5 pr-3">Type</th>
                      <th className="pb-2.5 pr-3 text-right">Total</th>
                      <th className="pb-2.5 pr-3 text-right">Avg / Mo</th>
                      <th className="pb-2.5 text-right">MoM</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60">
                    {cats.map((c) => (
                      <tr key={c.category}>
                        <td className="py-2.5 pr-3 font-medium text-white">{c.category}</td>
                        <td className="py-2.5 pr-3">
                          <span
                            className={`rounded-md px-2 py-0.5 text-[10px] font-medium ${
                              c.category_type === 'Essential'
                                ? 'bg-blue-500/15 text-blue-300'
                                : 'bg-violet-500/15 text-violet-300'
                            }`}
                          >
                            {c.category_type}
                          </span>
                        </td>
                        <td className="py-2.5 pr-3 text-right font-mono">{formatInr(c.amount)}</td>
                        <td className="py-2.5 pr-3 text-right font-mono text-slate-300">
                          {formatInr(c.monthly_average)}
                        </td>
                        <td
                          className={`py-2.5 text-right font-mono ${
                            c.mom_change_pct > 5
                              ? 'text-rose-400'
                              : c.mom_change_pct < -5
                              ? 'text-emerald-400'
                              : 'text-slate-400'
                          }`}
                        >
                          {c.mom_change_pct > 0 ? `+${c.mom_change_pct}%` : `${c.mom_change_pct}%`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="fintech-card p-5">
              <h2 className="mb-1 text-base font-semibold text-white">Spend by Category</h2>
              <p className="mb-4 text-xs text-slate-400">Total observed outflows in selected window</p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={cats} layout="vertical" margin={{ left: 4, right: 12 }}>
                    <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" horizontal={false} />
                    <XAxis type="number" stroke="#94A3B8" fontSize={11} tickFormatter={formatAxisInr} />
                    <YAxis type="category" dataKey="category" stroke="#CBD5E1" fontSize={11} width={96} />
                    <Tooltip
                      formatter={(v) => [formatInr(v, 2), 'Spend']}
                      contentStyle={{
                        backgroundColor: '#0F172A',
                        borderColor: '#233252',
                        borderRadius: '12px',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="amount" fill="#3B82F6" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="fintech-card p-5">
              <h3 className="mb-1 text-base font-semibold text-white">
                Explainable Unusual Transactions
              </h3>
              <p className="mb-4 text-xs text-slate-400">
                Flagged via dataset Z-score and per-category IQR thresholds
              </p>
              {anomalies.length ? (
                <div className="space-y-3">
                  {anomalies.map((a, idx) => (
                    <div key={idx} className="rounded-xl border border-amber-500/30 bg-surface p-3.5 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-white">
                          {a.merchant} · {a.category}
                        </span>
                        <span className="font-mono font-bold text-amber-300">
                          {formatInr(a.amount, 2)}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-400">{a.date} — {a.reason}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No unusual spending spikes detected.</p>
              )}
            </div>

            <div className="fintech-card p-5">
              <h3 className="mb-1 text-base font-semibold text-white">
                Possible Duplicate Charges
              </h3>
              <p className="mb-4 text-xs text-slate-400">
                Candidates for manual review only — never labeled fraud automatically
              </p>
              {dups.length ? (
                <div className="space-y-3">
                  {dups.map((d, idx) => (
                    <div key={idx} className="rounded-xl border border-border bg-surface p-3.5 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-white">
                          {d.merchant} ({d.occurrences}x)
                        </span>
                        <span className="font-mono font-bold text-rose-300">
                          {formatInr(d.amount, 2)}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-300">
                        {d.date} · Confidence: {Math.round(d.confidence_score * 100)}%
                      </p>
                      <p className="mt-0.5 text-[11px] text-slate-400">{d.match_basis}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No duplicate candidate groups found.</p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
