import React, { useMemo, useState } from 'react';
import { BellPlus, Repeat, CreditCard, Users } from 'lucide-react';
import { createReminder, getRecurringPayments, getTransactions } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';
import { KpiCard } from '../components/KpiCard';
import { MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';

const CADENCE_ANNUAL_MULTIPLIERS = {
  Weekly: 52,
  Biweekly: 26,
  'Bi-weekly': 26,
  Monthly: 12,
  Quarterly: 4,
  Annual: 1,
};

function estimateAnnualSubscription(item) {
  if (typeof item.annualized_amount === 'number' && !Number.isNaN(item.annualized_amount)) {
    return item.annualized_amount;
  }
  const mult = CADENCE_ANNUAL_MULTIPLIERS[item.cadence] || 0;
  return Number(item.average_amount || 0) * mult;
}

export function SubscriptionsPage({ refreshTick, onDataChanged }) {
  const { showToast } = useToast();
  const {
    data: txns,
    loading: txLoading,
    error: txError,
    refresh: refreshTx,
  } = useApiData(getTransactions, [refreshTick]);
  const { data, loading, error, refresh } = useApiData(getRecurringPayments, [refreshTick]);
  const [filter, setFilter] = useState('All');
  const [savingKey, setSavingKey] = useState(null);

  const items = data || [];
  const classes = useMemo(
    () => ['All', ...Array.from(new Set(items.map((i) => i.classification)))],
    [items]
  );

  const filtered = filter === 'All' ? items : items.filter((i) => i.classification === filter);

  const subs = items.filter((i) => i.classification === 'Likely Subscription');
  const bills = items.filter((i) => i.classification === 'Recurring Bill');
  const p2p = items.filter((i) => i.classification === 'Repeated P2P Transfer');

  const subCycleTotal = subs.reduce((acc, s) => acc + Number(s.average_amount || 0), 0);
  const subAnnualTotal = subs.reduce((acc, s) => acc + estimateAnnualSubscription(s), 0);
  const billCycleTotal = bills.reduce((acc, b) => acc + Number(b.average_amount || 0), 0);

  const handleAddReminder = async (item) => {
    setSavingKey(item.merchant);
    try {
      await createReminder(
        `Review ${item.merchant} (${item.classification})`,
        'In 7 days',
        `Avg ${formatInr(item.average_amount, 2)} · ${item.cadence} · confidence ${Math.round(
          item.confidence_score * 100
        )}%`
      );
      showToast('success', 'Reminder created', `Added review reminder for ${item.merchant}`);
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Failed to add reminder', extractApiError(err).message);
    } finally {
      setSavingKey(null);
    }
  };

  if (error || txError) return <ErrorBanner message={error || txError} onRetry={error ? refresh : refreshTx} />;
  if (loading || txLoading) {
    return (
      <div className="space-y-6">
        <MetricSkeleton count={4} />
        <TableSkeleton />
      </div>
    );
  }
  if (!txns || !txns.length) return <EmptyState />;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Likely Subscriptions"
          value={String(subs.length)}
          icon={Repeat}
          iconTone="blue"
          subtitle={`${formatInr(subCycleTotal)} per-charge sum`}
        />
        <KpiCard
          title="Recurring Bills"
          value={String(bills.length)}
          icon={CreditCard}
          iconTone="emerald"
          subtitle={`${formatInr(billCycleTotal)} per-charge sum`}
        />
        <KpiCard
          title="Repeated P2P"
          value={String(p2p.length)}
          icon={Users}
          iconTone="amber"
          subtitle="Person-to-person transfers"
        />
        <KpiCard
          title="Est. Annual Subscriptions"
          value={formatInr(subAnnualTotal)}
          iconTone="violet"
          subtitle="Cadence-adjusted projection"
        />
      </div>

      <div className="flex flex-wrap gap-2">
        {classes.map((cls) => (
          <button
            key={cls}
            type="button"
            onClick={() => setFilter(cls)}
            className={`rounded-xl px-3.5 py-2 text-xs font-medium transition ${
              filter === cls
                ? 'bg-blue-600 text-white'
                : 'border border-border bg-card text-slate-300 hover:bg-elevated'
            }`}
          >
            {cls}
          </button>
        ))}
      </div>

      <div className="fintech-card overflow-hidden p-5">
        {filtered.length === 0 ? (
          <p className="text-sm text-slate-400">No recurring patterns match this filter.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="pb-3 pr-4">Merchant</th>
                  <th className="pb-3 pr-4">Classification</th>
                  <th className="pb-3 pr-4">Cadence</th>
                  <th className="pb-3 pr-4 text-right">Payments</th>
                  <th className="pb-3 pr-4 text-right">Avg Amount</th>
                  <th className="pb-3 pr-4 text-right">Confidence</th>
                  <th className="pb-3 pr-4">Next Expected</th>
                  <th className="pb-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {filtered.map((item) => (
                  <tr key={item.merchant} className="hover:bg-elevated/40">
                    <td className="py-3 pr-4 font-semibold text-white">{item.merchant}</td>
                    <td className="py-3 pr-4">
                      <span className="rounded-lg border border-border bg-surface px-2 py-0.5 text-[11px] text-slate-200">
                        {item.classification}
                      </span>
                    </td>
                    <td className="py-3 pr-4 text-slate-300">{item.cadence}</td>
                    <td className="py-3 pr-4 text-right font-mono">{item.payments}</td>
                    <td className="py-3 pr-4 text-right font-mono font-semibold text-slate-100">
                      {formatInr(item.average_amount, 2)}
                    </td>
                    <td className="py-3 pr-4 text-right font-mono text-blue-300">
                      {Math.round(item.confidence_score * 100)}%
                    </td>
                    <td className="py-3 pr-4 font-mono text-slate-400">
                      {item.next_expected || '—'}
                    </td>
                    <td className="py-3 text-right">
                      <button
                        type="button"
                        disabled={savingKey === item.merchant}
                        onClick={() => handleAddReminder(item)}
                        className="btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        <BellPlus className="h-3.5 w-3.5" /> Remind
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
