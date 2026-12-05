import React, { useMemo, useState } from 'react';
import { Trash2, Plus, CheckCircle2, Bell } from 'lucide-react';
import {
  createBudget,
  createReminder,
  deleteBudget,
  deleteReminder,
  getBudgets,
  getReminders,
  getSavingsOpportunities,
  getSettings,
  getTransactions,
  updateReminderStatus,
} from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';
import { KpiCard } from '../components/KpiCard';
import { MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { ErrorBanner } from '../components/ErrorBanner';

const CATEGORIES = [
  'Food & Dining',
  'Transport',
  'Shopping',
  'Bills & Utilities',
  'Entertainment',
  'Health',
  'Groceries',
  'Rent',
  'Other',
];

export function BudgetsPage({ refreshTick, onDataChanged }) {
  const { showToast } = useToast();
  const { data: budgets, loading, error, refresh } = useApiData(getBudgets, [refreshTick]);
  const {
    data: reminders,
    error: remError,
    refresh: refreshReminders,
  } = useApiData(getReminders, [refreshTick]);
  const { data: txns, error: txError } = useApiData(getTransactions, [refreshTick]);
  const { data: settings } = useApiData(getSettings, [refreshTick]);
  const defaultMonthlyGoal = Number(settings?.default_savings_goal ?? 3000);
  const { data: savingsData } = useApiData(
    () => getSavingsOpportunities(defaultMonthlyGoal),
    [defaultMonthlyGoal, refreshTick]
  );

  const [category, setCategory] = useState('Food & Dining');
  const [limit, setLimit] = useState(3000);
  const [remTitle, setRemTitle] = useState('');
  const [remDue, setRemDue] = useState('In 7 days');

  const { latestMonth, spendByCat } = useMemo(() => {
    const rows = (txns || []).filter((t) => t.direction === 'expense');
    if (!rows.length) return { latestMonth: 'No data', spendByCat: {} };
    const months = Array.from(new Set(rows.map((r) => String(r.date).slice(0, 7)))).sort();
    const latest = months[months.length - 1];
    const map = {};
    for (const r of rows) {
      if (String(r.date).startsWith(latest)) {
        map[r.category] = (map[r.category] || 0) + Number(r.amount || 0);
      }
    }
    return { latestMonth: latest, spendByCat: map };
  }, [txns]);

  const budgetList = budgets || [];
  const categoryOptions = useMemo(() => {
    const merged = new Set([
      ...CATEGORIES,
      ...Object.keys(spendByCat),
      ...budgetList.map((b) => b.category).filter(Boolean),
    ]);
    return Array.from(merged).sort();
  }, [spendByCat, budgetList]);
  const totalBudget = budgetList.reduce((acc, b) => acc + Number(b.monthly_limit || 0), 0);
  const totalSpent = budgetList.reduce((acc, b) => acc + Number(spendByCat[b.category] || 0), 0);

  const handleSaveBudget = async (e) => {
    e.preventDefault();
    try {
      await createBudget(category, Number(limit));
      showToast('success', 'Budget saved', `${category}: ${formatInr(limit)}/mo`);
      refresh();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Failed to save budget', extractApiError(err).message);
    }
  };

  const handleDeleteBudget = async (id) => {
    try {
      await deleteBudget(id);
      showToast('info', 'Budget removed');
      refresh();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Delete failed', extractApiError(err).message);
    }
  };

  const handleCreateReminder = async (e) => {
    e.preventDefault();
    if (!remTitle.trim()) return;
    try {
      await createReminder(remTitle.trim(), remDue.trim() || 'In 7 days', '');
      setRemTitle('');
      showToast('success', 'Reminder created');
      refreshReminders();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Failed to create reminder', extractApiError(err).message);
    }
  };

  const toggleReminder = async (r) => {
    const next = r.status === 'completed' ? 'pending' : 'completed';
    try {
      await updateReminderStatus(r.id, next);
      refreshReminders();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Update failed', extractApiError(err).message);
    }
  };

  const handleDeleteReminder = async (id) => {
    try {
      await deleteReminder(id);
      showToast('info', 'Reminder deleted');
      refreshReminders();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Delete failed', extractApiError(err).message);
    }
  };

  if (error || txError) return <ErrorBanner message={error || txError} onRetry={refresh} />;
  if (loading) {
    return (
      <div className="space-y-6">
        <MetricSkeleton count={3} />
        <TableSkeleton />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard title="Active Budgets" value={String(budgetList.length)} />
        <KpiCard title="Total Monthly Budget" value={formatInr(totalBudget)} />
        <KpiCard
          title={`Tracked Spend (${latestMonth})`}
          value={formatInr(totalSpent)}
          delta={totalBudget > 0 ? `${Math.round((totalSpent / totalBudget) * 100)}% used` : null}
          deltaTone={totalSpent > totalBudget ? 'negative' : 'positive'}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="fintech-card p-5 lg:col-span-2">
          <h2 className="mb-1 text-base font-semibold text-white">Category Budget Usage</h2>
          <p className="mb-4 text-xs text-slate-400">
            Observed spending in {latestMonth} compared to configured limits
          </p>
          {budgetList.length === 0 ? (
            <p className="text-sm text-slate-400">No budgets configured yet. Add one on the right.</p>
          ) : (
            <div className="space-y-4">
              {budgetList.map((b) => {
                const spent = Number(spendByCat[b.category] || 0);
                const lim = Number(b.monthly_limit || 1);
                const actualPct = Math.round((spent / lim) * 100);
                const barPct = Math.min(100, actualPct);
                const over = spent > lim;
                return (
                  <div key={b.id} className="rounded-xl border border-border bg-surface p-4">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-white">{b.category}</p>
                        <p className="mt-0.5 font-mono text-xs text-slate-300">
                          {formatInr(spent, 2)} / {formatInr(lim, 2)}{' '}
                          <span className={over ? 'text-rose-400' : 'text-emerald-400'}>
                            ({actualPct}% · {over ? 'Over budget' : 'On track'})
                          </span>
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteBudget(b.id)}
                        className="rounded-lg p-2 text-slate-400 hover:bg-rose-500/10 hover:text-rose-400"
                        aria-label={`Delete ${b.category} budget`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-canvas">
                      <div
                        className={`h-full rounded-full transition-all ${
                          over ? 'bg-rose-500' : 'bg-emerald-500'
                        }`}
                        style={{ width: `${barPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <form onSubmit={handleSaveBudget} className="fintech-card space-y-4 p-5">
          <div>
            <h2 className="text-base font-semibold text-white">Create or Update Budget</h2>
            <p className="text-xs text-slate-400">Persists directly in SQLite</p>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="fintech-input"
            >
              {categoryOptions.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">Monthly Limit (₹)</label>
            <input
              type="number"
              min={1}
              step={250}
              value={limit}
              onChange={(e) => setLimit(e.target.value)}
              className="fintech-input font-mono"
            />
          </div>
          <button type="submit" className="btn-primary w-full">
            <Plus className="h-4 w-4" /> Save Budget
          </button>
        </form>
      </div>

      {(savingsData?.savings_suggestions || []).length > 0 && (
        <div className="fintech-card p-5">
          <h3 className="mb-1 text-base font-semibold text-white">Suggested Spending Limits</h3>
          <p className="mb-4 text-xs text-slate-400">
            Calculated from observed monthly category averages for your{' '}
            {formatInr(defaultMonthlyGoal)} monthly savings target
          </p>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {savingsData.savings_suggestions.map((s) => (
              <div key={s.category} className="flex flex-col justify-between rounded-xl border border-border bg-surface p-4 text-xs">
                <div>
                  <p className="font-semibold text-white">{s.category}</p>
                  <p className="mt-1 text-slate-400">
                    Current avg: {formatInr(s.current_monthly_avg)}/mo
                  </p>
                  <p className="mt-0.5 font-mono font-semibold text-blue-300">
                    Suggested cap: {formatInr(s.suggested_monthly_budget)}/mo
                  </p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await createBudget(s.category, s.suggested_monthly_budget);
                      showToast('success', 'Applied suggested limit', s.category);
                      refresh();
                      if (onDataChanged) onDataChanged();
                    } catch (err) {
                      showToast('error', 'Failed to apply limit', extractApiError(err).message);
                    }
                  }}
                  className="btn-secondary mt-3 w-full py-1.5 text-xs"
                >
                  Apply Limit
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Reminders Section */}
      <div className="fintech-card p-5">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="flex items-center gap-2 text-base font-semibold text-white">
              <Bell className="h-4 w-4 text-blue-400" /> Financial Review Reminders
            </h3>
            <p className="text-xs text-slate-400">
              Reminders created manually or approved from the AI Investigator
            </p>
          </div>
          <form onSubmit={handleCreateReminder} className="flex flex-wrap gap-2">
            <input
              type="text"
              value={remTitle}
              onChange={(e) => setRemTitle(e.target.value)}
              placeholder="Reminder title..."
              className="fintech-input w-48 py-1.5 text-xs"
            />
            <input
              type="text"
              value={remDue}
              onChange={(e) => setRemDue(e.target.value)}
              placeholder="Due date"
              className="fintech-input w-28 py-1.5 text-xs"
            />
            <button type="submit" className="btn-primary py-1.5 text-xs">
              Add
            </button>
          </form>
        </div>

        {remError && <ErrorBanner message={remError} onRetry={refreshReminders} />}

        {!remError && (reminders || []).length === 0 ? (
          <p className="text-xs text-slate-400">No reminders saved yet.</p>
        ) : (
          <div className="space-y-2.5">
            {(reminders || []).map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-surface p-3.5 text-xs"
              >
                <div>
                  <p className={`font-semibold ${r.status === 'completed' ? 'line-through text-slate-500' : 'text-white'}`}>
                    {r.title}{' '}
                    <span className="ml-1 font-normal text-slate-400">({r.due_date})</span>
                  </p>
                  {r.note && <p className="mt-0.5 text-slate-400">{r.note}</p>}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => toggleReminder(r)}
                    className="btn-secondary py-1 text-xs"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {r.status === 'completed' ? 'Reopen' : 'Mark Done'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteReminder(r.id)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/10 hover:text-rose-400"
                    aria-label={`Delete reminder ${r.title}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
