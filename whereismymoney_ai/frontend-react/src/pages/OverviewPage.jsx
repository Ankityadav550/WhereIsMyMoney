import React, { useState } from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import {
  TrendingUp,
  TrendingDown,
  Wallet,
  HeartPulse,
  ArrowUpRight,
  ArrowDownRight,
} from 'lucide-react';
import { getOverview } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { formatAxisInr, formatInr } from '../utils/format';
import { KpiCard } from '../components/KpiCard';
import { PeriodFilterBar } from '../components/PeriodFilterBar';
import { CardSkeleton, MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';

const CHART_COLORS = [
  '#3B82F6',
  '#10B981',
  '#8B5CF6',
  '#F59E0B',
  '#F43F5E',
  '#06B6D4',
  '#FB923C',
  '#64748B',
];

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-border bg-surface/95 px-3.5 py-2.5 text-xs shadow-xl backdrop-blur-md">
      {label && <p className="mb-1.5 font-semibold text-slate-200">{label}</p>}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={entry.dataKey || entry.name || idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-slate-300">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color || entry.payload?.fill }} />
              {entry.name}
            </span>
            <span className="font-mono font-semibold text-white">
              {formatInr(entry.value, 2)}
              {entry.payload?.share_pct !== undefined ? ` (${entry.payload.share_pct}%)` : ''}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function OverviewPage({ refreshTick }) {
  const [period, setPeriod] = useState('all');
  const [startDate, setStartDate] = useState('2025-01-01');
  const [endDate, setEndDate] = useState(new Date().toISOString().slice(0, 10));

  const { data, loading, error, refresh } = useApiData(
    () => getOverview({ period, startDate, endDate }),
    [period, startDate, endDate, refreshTick]
  );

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
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <CardSkeleton />
            <CardSkeleton />
          </div>
          <TableSkeleton />
        </div>
      )}

      {!loading && !error && data && data.transaction_count === 0 && (
        <EmptyState
          title={
            data.period_meta?.anchor_date
              ? 'No transactions in selected range'
              : 'No transactions imported yet'
          }
          description={
            data.period_meta?.anchor_date
              ? `Statement data spans ${data.period_meta.dataset_min_date} to ${data.period_meta.dataset_max_date}. Try selecting "All time" or adjusting your custom range.`
              : 'Upload a Paytm Excel statement, CSV, or PDF from the sidebar to see real-time metrics.'
          }
        />
      )}

      {!loading && !error && data && data.transaction_count > 0 && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
            <span>
              Showing <strong className="text-slate-200">{data.transaction_count}</strong>{' '}
              transactions from{' '}
              <code className="rounded bg-card px-1.5 py-0.5 text-slate-300">
                {data.period_meta?.start_date}
              </code>{' '}
              to{' '}
              <code className="rounded bg-card px-1.5 py-0.5 text-slate-300">
                {data.period_meta?.end_date}
              </code>
            </span>
          </div>

          {/* KPI Grid */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              title="Total Income"
              value={formatInr(data.total_income)}
              icon={TrendingUp}
              iconTone="emerald"
              subtitle="Inflows in period"
            />
            <KpiCard
              title="Total Expenses"
              value={formatInr(data.total_expense)}
              icon={TrendingDown}
              iconTone="rose"
              subtitle="Outflows in period"
            />
            <KpiCard
              title="Net Cash Flow"
              value={formatInr(data.net_cash_flow)}
              icon={Wallet}
              iconTone={data.net_cash_flow >= 0 ? 'blue' : 'rose'}
              delta={`${data.savings_rate}% savings rate`}
              deltaTone={data.net_cash_flow >= 0 ? 'positive' : 'negative'}
            />
            <KpiCard
              title="Financial Health"
              value={`${data.financial_health?.score ?? 0} / 100`}
              icon={HeartPulse}
              iconTone={
                (data.financial_health?.score ?? 0) >= 75
                  ? 'emerald'
                  : (data.financial_health?.score ?? 0) >= 50
                  ? 'amber'
                  : 'rose'
              }
              delta={data.financial_health?.rating || 'Moderate'}
              deltaTone={
                (data.financial_health?.score ?? 0) >= 75
                  ? 'positive'
                  : (data.financial_health?.score ?? 0) >= 50
                  ? 'warning'
                  : 'negative'
              }
            />
          </div>

          {/* Charts Row 1 */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="fintech-card p-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">Monthly Spending Trend</h2>
                <p className="text-xs text-slate-400">Expense trajectory across observed months</p>
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.monthly_cashflow || []}>
                    <defs>
                      <linearGradient id="expGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#3B82F6" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#3B82F6" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="month" stroke="#94A3B8" fontSize={12} tickLine={false} />
                    <YAxis stroke="#94A3B8" fontSize={12} tickLine={false} tickFormatter={formatAxisInr} />
                    <Tooltip content={<ChartTooltip />} />
                    <Area
                      type="monotone"
                      dataKey="expense"
                      name="Expenses"
                      stroke="#3B82F6"
                      strokeWidth={2.5}
                      fill="url(#expGrad)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="fintech-card p-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">Income vs. Expenses</h2>
                <p className="text-xs text-slate-400">Monthly cash-flow comparison</p>
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.monthly_cashflow || []}>
                    <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="month" stroke="#94A3B8" fontSize={12} tickLine={false} />
                    <YAxis stroke="#94A3B8" fontSize={12} tickLine={false} tickFormatter={formatAxisInr} />
                    <Tooltip content={<ChartTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="income" name="Income" fill="#10B981" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="expense" name="Expenses" fill="#F43F5E" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Charts Row 2 */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="fintech-card p-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">Category-wise Spending</h2>
                <p className="text-xs text-slate-400">Proportional share of total expenses</p>
              </div>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.category_spending || []}
                      dataKey="amount"
                      nameKey="category"
                      innerRadius={58}
                      outerRadius={92}
                      paddingAngle={2}
                    >
                      {(data.category_spending || []).map((entry, idx) => (
                        <Cell key={entry.category} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                {(data.category_spending || []).map((cat, idx) => (
                  <span
                    key={cat.category}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface/80 px-2 py-1 text-[11px] text-slate-300"
                  >
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }}
                    />
                    {cat.category} ({cat.share_pct}%)
                  </span>
                ))}
              </div>
            </div>

            <div className="fintech-card p-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">Top Spending Categories</h2>
                <p className="text-xs text-slate-400">Highest categories with essential/discretionary tags</p>
              </div>
              <div className="space-y-3.5">
                {(data.top_categories || []).map((cat, idx) => (
                  <div key={cat.category} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2">
                        <span
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }}
                        />
                        <span className="font-medium text-slate-200">{cat.category}</span>
                        <span className="rounded-md bg-surface px-1.5 py-0.5 text-[10px] text-slate-400">
                          {cat.category_type}
                        </span>
                      </div>
                      <span className="font-mono font-semibold text-slate-100">
                        {formatInr(cat.amount)} ({cat.share_pct}%)
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-surface">
                      <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.min(100, cat.share_pct)}%`,
                          backgroundColor: CHART_COLORS[idx % CHART_COLORS.length],
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Bottom Row: Recent Transactions & Health Factors */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <div className="fintech-card overflow-hidden p-5 xl:col-span-2">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">Recent Transactions</h2>
                <p className="text-xs text-slate-400">Latest imported records in this period</p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border text-[11px] uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="pb-2.5 pr-4">Date</th>
                      <th className="pb-2.5 pr-4">Merchant</th>
                      <th className="pb-2.5 pr-4">Category</th>
                      <th className="pb-2.5 text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60">
                    {(data.recent_transactions || []).map((tx, i) => (
                      <tr key={tx.id || i} className="hover:bg-elevated/40">
                        <td className="whitespace-nowrap py-2.5 pr-4 font-mono text-slate-400">
                          {tx.date}
                        </td>
                        <td className="py-2.5 pr-4 font-medium text-slate-200">{tx.merchant}</td>
                        <td className="py-2.5 pr-4">
                          <span className="rounded-lg border border-border bg-surface px-2 py-0.5 text-[11px] text-slate-300">
                            {tx.category}
                          </span>
                        </td>
                        <td className="whitespace-nowrap py-2.5 text-right font-mono font-semibold">
                          <span
                            className={`inline-flex items-center gap-1 ${
                              tx.direction === 'income' ? 'text-emerald-400' : 'text-rose-400'
                            }`}
                          >
                            {tx.direction === 'income' ? (
                              <ArrowDownRight className="h-3.5 w-3.5" />
                            ) : (
                              <ArrowUpRight className="h-3.5 w-3.5" />
                            )}
                            {formatInr(tx.amount, 2)}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="fintech-card p-5">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-white">Health Indicator</h2>
                  <p className="text-xs text-slate-400">Transparent score breakdown</p>
                </div>
                <span className="rounded-full border border-blue-500/30 bg-blue-500/10 px-2.5 py-1 font-mono text-xs font-bold text-blue-300">
                  {data.financial_health?.score ?? 0}/100
                </span>
              </div>
              <ul className="space-y-2.5 text-xs text-slate-300">
                {(data.financial_health?.factors || []).map((f, i) => (
                  <li key={i} className="rounded-xl border border-border/70 bg-surface/70 p-3">
                    {f}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
