import React, { useState } from 'react';
import { PiggyBank, Plus, Trash2 } from 'lucide-react';
import {
  createGoal,
  deleteGoal,
  getGoals,
  getSavingsOpportunities,
  getSettings,
  updateGoal,
} from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';
import { KpiCard } from '../components/KpiCard';
import { MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { ErrorBanner } from '../components/ErrorBanner';

export function GoalsPage({ refreshTick, onDataChanged }) {
  const { showToast } = useToast();
  const { data: goals, loading, error, refresh } = useApiData(getGoals, [refreshTick]);
  const { data: settings } = useApiData(getSettings, [refreshTick]);
  const defaultMonthly = Number(settings?.default_savings_goal || 3000);
  const { data: sav } = useApiData(() => getSavingsOpportunities(defaultMonthly), [defaultMonthly, refreshTick]);

  const [name, setName] = useState('');
  const [targetAmount, setTargetAmount] = useState(25000);
  const [currentSaved, setCurrentSaved] = useState(0);
  const [monthlyTarget, setMonthlyTarget] = useState(3000);
  const [targetDate, setTargetDate] = useState('');
  const [editSaved, setEditSaved] = useState({});

  const list = goals || [];
  const totalTarget = list.reduce((acc, g) => acc + Number(g.target_amount || 0), 0);
  const totalSaved = list.reduce((acc, g) => acc + Number(g.current_saved || 0), 0);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      await createGoal({
        name: name.trim(),
        target_amount: Number(targetAmount),
        current_saved: Number(currentSaved),
        monthly_target: Number(monthlyTarget),
        target_date: targetDate.trim(),
      });
      setName('');
      showToast('success', 'Savings goal created');
      refresh();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Failed to create goal', extractApiError(err).message);
    }
  };

  const handleUpdateSaved = async (g) => {
    const raw = editSaved[g.id] ?? g.current_saved;
    const val = Number(raw);
    if (String(raw).trim() === '' || Number.isNaN(val) || val < 0) {
      showToast('error', 'Validation error', 'Enter a valid non-negative saved amount.');
      return;
    }
    try {
      await updateGoal(g.id, {
        current_saved: val,
        status: val >= g.target_amount ? 'completed' : 'active',
      });
      showToast('success', 'Progress updated', g.name);
      refresh();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Update failed', extractApiError(err).message);
    }
  };

  if (error) return <ErrorBanner message={error} onRetry={refresh} />;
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
        <KpiCard
          title="Active Goals"
          value={String(list.filter((g) => g.status === 'active').length)}
          icon={PiggyBank}
          iconTone="emerald"
        />
        <KpiCard title="Total Target" value={formatInr(totalTarget)} />
        <KpiCard title="Saved So Far" value={formatInr(totalSaved)} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="fintech-card space-y-4 p-5 lg:col-span-2">
          <div>
            <h2 className="text-base font-semibold text-white">Your Savings Goals</h2>
            <p className="text-xs text-slate-400">Stored persistently in SQLite</p>
          </div>
          {list.length === 0 ? (
            <p className="text-sm text-slate-400">No savings goals yet. Create one on the right.</p>
          ) : (
            <div className="space-y-4">
              {list.map((g) => {
                const target = Number(g.target_amount || 0);
                const pct = target > 0 ? Math.min(100, Math.round((g.current_saved / target) * 100)) : 0;
                const rem = Math.max(0, target - g.current_saved);
                const eta = g.monthly_target > 0 && rem > 0 ? ` · ~${(rem / g.monthly_target).toFixed(1)} mo left` : '';
                return (
                  <div key={g.id} className="rounded-xl border border-border bg-surface p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-white">
                          {g.name}{' '}
                          <span className="ml-1 rounded bg-elevated px-2 py-0.5 text-[10px] uppercase text-slate-300">
                            {g.status}
                          </span>
                        </p>
                        <p className="mt-0.5 font-mono text-xs text-slate-300">
                          {formatInr(g.current_saved)} / {formatInr(g.target_amount)} ({pct}%){eta}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await deleteGoal(g.id);
                            showToast('info', 'Savings goal deleted', g.name);
                            refresh();
                            if (onDataChanged) onDataChanged();
                          } catch (err) {
                            showToast('error', 'Delete failed', extractApiError(err).message);
                          }
                        }}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/10 hover:text-rose-400"
                        aria-label={`Delete ${g.name}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-canvas">
                      <div className="h-full rounded-full bg-emerald-500" style={{ width: `${pct}%` }} />
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <input
                        type="number"
                        min={0}
                        step={500}
                        value={editSaved[g.id] ?? g.current_saved}
                        onChange={(e) =>
                          setEditSaved((prev) => ({ ...prev, [g.id]: e.target.value }))
                        }
                        className="fintech-input w-36 py-1.5 font-mono text-xs"
                      />
                      <button
                        type="button"
                        onClick={() => handleUpdateSaved(g)}
                        className="btn-secondary py-1.5 text-xs"
                      >
                        Update Saved
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <form onSubmit={handleCreate} className="fintech-card space-y-3.5 p-5">
          <div>
            <h2 className="text-base font-semibold text-white">New Savings Goal</h2>
            <p className="text-xs text-slate-400">Set target and monthly savings pace</p>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-300">Goal Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Emergency Fund"
              className="fintech-input"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-300">Target Amount (₹)</label>
            <input
              type="number"
              min={500}
              step={1000}
              value={targetAmount}
              onChange={(e) => setTargetAmount(e.target.value)}
              className="fintech-input font-mono"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-300">Already Saved (₹)</label>
            <input
              type="number"
              min={0}
              step={500}
              value={currentSaved}
              onChange={(e) => setCurrentSaved(e.target.value)}
              className="fintech-input font-mono"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-300">Monthly Target (₹)</label>
            <input
              type="number"
              min={0}
              step={500}
              value={monthlyTarget}
              onChange={(e) => setMonthlyTarget(e.target.value)}
              className="fintech-input font-mono"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-300">Target Date (optional)</label>
            <input
              type="text"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
              placeholder="2025-12-31"
              className="fintech-input"
            />
          </div>
          <button type="submit" className="btn-primary w-full">
            <Plus className="h-4 w-4" /> Create Goal
          </button>
        </form>
      </div>

      {sav?.calculated_baseline?.months_observed > 0 && (
        <div className="fintech-card p-5">
          <h3 className="mb-1 text-base font-semibold text-white">Observed Cash-Flow Capacity</h3>
          <p className="mb-4 text-xs text-slate-400">{sav.note}</p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <KpiCard
              title="Avg Monthly Income"
              value={formatInr(sav.calculated_baseline.avg_monthly_income)}
            />
            <KpiCard
              title="Avg Monthly Expense"
              value={formatInr(sav.calculated_baseline.avg_monthly_expense)}
            />
            <KpiCard
              title="Observed Monthly Surplus"
              value={formatInr(sav.calculated_baseline.current_monthly_surplus)}
            />
          </div>
        </div>
      )}
    </div>
  );
}
