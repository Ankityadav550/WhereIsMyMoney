import React, { useEffect, useState } from 'react';
import {
  BrainCircuit,
  CheckCircle2,
  Clock,
  Loader2,
  ShieldCheck,
  Sparkles,
  Wrench,
  XCircle,
} from 'lucide-react';
import { approveAgentRun, getSettings, getTransactions, runInvestigation } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';
import { MarkdownText } from '../components/MarkdownText';
import { CardSkeleton } from '../components/Skeleton';

const PRESET_GOALS = [
  'Investigate why my spending increased this month and help me save ₹3,000.',
  'Identify recurring subscriptions and bills I can cut to save ₹2,000.',
  'Check for possible duplicate charges and unusual high-value transactions.',
  'Perform a full audit of my spending and build a realistic savings plan.',
];

export function InvestigatorPage({ refreshTick, onDataChanged }) {
  const { showToast } = useToast();
  const {
    data: txns,
    loading: txLoading,
    error: txError,
    refresh: refreshTx,
  } = useApiData(getTransactions, [refreshTick]);
  const { data: settings } = useApiData(getSettings, [refreshTick]);

  const [goal, setGoal] = useState(PRESET_GOALS[0]);
  const [savingsTarget, setSavingsTarget] = useState(3000);
  const [targetTouched, setTargetTouched] = useState(false);

  useEffect(() => {
    if (!targetTouched && settings?.default_savings_goal !== undefined) {
      setSavingsTarget(Number(settings.default_savings_goal));
    }
  }, [settings, targetTouched]);
  const [requireConfirm, setRequireConfirm] = useState(true);
  const [running, setRunning] = useState(false);
  const [approving, setApproving] = useState(false);
  const [result, setResult] = useState(null);
  const [decisions, setDecisions] = useState({});

  const handleRun = async (e) => {
    e.preventDefault();
    if (!goal.trim()) return;
    setRunning(true);
    try {
      const res = await runInvestigation({
        goal: goal.trim(),
        monthly_savings_goal: Number(savingsTarget || 0),
        auto_execute: !requireConfirm,
      });
      setResult(res);
      const initDec = {};
      for (const act of res.planned_actions || []) {
        initDec[act.action_index] = {
          approved: true,
          override_amount: act.type === 'budget' ? act.amount : null,
        };
      }
      setDecisions(initDec);
      showToast(
        'success',
        'Investigation finished',
        `${(res.selected_tools || []).length} tool(s) executed (${res.mode})`
      );
      if (res.status === 'completed' && onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Investigation failed', extractApiError(err).message);
    } finally {
      setRunning(false);
    }
  };

  const handleApproval = async (approveSelected) => {
    if (!result?.run_id) return;
    setApproving(true);
    try {
      const payload = (result.planned_actions || []).map((act) => {
        const d = decisions[act.action_index] || { approved: true };
        return {
          action_index: act.action_index,
          approved: approveSelected ? Boolean(d.approved) : false,
          override_amount:
            act.type === 'budget' && d.override_amount ? Number(d.override_amount) : null,
        };
      });
      const updated = await approveAgentRun(result.run_id, { decisions: payload });
      setResult((prev) => ({
        ...prev,
        ...updated,
        execution: updated.executed_actions || [],
      }));
      showToast(
        approveSelected ? 'success' : 'info',
        approveSelected ? 'Approved actions executed & verified' : 'Plan declined',
        `Run #${result.run_id} is now ${updated.status}`
      );
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Approval failed', extractApiError(err).message);
    } finally {
      setApproving(false);
    }
  };

  if (txError) return <ErrorBanner message={txError} onRetry={refreshTx} />;
  if (txLoading) return <CardSkeleton height="h-80" />;
  if (!txns || !txns.length) return <EmptyState />;

  const statusTone = {
    awaiting_approval: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
    completed: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
    declined: 'border-slate-500/40 bg-slate-800 text-slate-300',
    failed: 'border-rose-500/40 bg-rose-500/10 text-rose-300',
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleRun} className="fintech-card space-y-4 p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-blue-500/30 bg-blue-500/10 text-blue-400">
              <BrainCircuit className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">Goal-Driven LangGraph Investigator</h2>
              <p className="text-xs text-slate-400">
                Selects only relevant analytical tools, builds an action plan, and verifies writes in SQLite.
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1 text-xs text-slate-300">
            <Sparkles className="h-3.5 w-3.5 text-blue-400" />
            {settings?.groq_configured
              ? `Groq Tool-Calling (${settings.groq_model})`
              : 'Deterministic Goal-Aware Engine'}
          </span>
        </div>

        <div className="flex flex-wrap gap-2">
          {PRESET_GOALS.map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => setGoal(preset)}
              className="rounded-xl border border-border bg-surface px-3 py-1.5 text-left text-xs text-slate-300 transition hover:border-blue-500/50 hover:text-white"
            >
              {preset}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
          <div className="lg:col-span-3">
            <label className="mb-1.5 block text-xs font-medium text-slate-300">
              Financial Investigation Goal
            </label>
            <textarea
              rows={3}
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              className="fintech-input resize-none"
              placeholder="Describe what you want the AI agent to investigate..."
            />
          </div>
          <div className="flex flex-col justify-between gap-3">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Monthly Savings Target (₹)
              </label>
              <input
                type="number"
                min={0}
                step={500}
                value={savingsTarget}
                onChange={(e) => {
                  setTargetTouched(true);
                  setSavingsTarget(e.target.value);
                }}
                className="fintech-input font-mono"
              />
            </div>
            <button type="submit" disabled={running} className="btn-primary w-full">
              {running ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Investigating...
                </>
              ) : (
                <>
                  <BrainCircuit className="h-4 w-4" /> Run Investigation
                </>
              )}
            </button>
          </div>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
          <input
            type="checkbox"
            checked={requireConfirm}
            onChange={(e) => setRequireConfirm(e.target.checked)}
            className="h-4 w-4 rounded border-border bg-surface text-blue-600 focus:ring-blue-500"
          />
          Require my confirmation before saving budgets or reminders to SQLite
        </label>
      </form>

      {result && (
        <div className="space-y-6">
          {/* Status & Summary */}
          <div className="fintech-card p-6">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-slate-400">Run #{result.run_id}</span>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                      statusTone[result.status] || statusTone.completed
                    }`}
                  >
                    {result.status}
                  </span>
                  <span className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-xs text-slate-300">
                    {result.mode}
                  </span>
                </div>
                <p className="mt-2 text-sm font-medium text-white">{result.goal}</p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(result.selected_tools || []).map((t) => (
                  <span
                    key={t}
                    className="inline-flex items-center gap-1 rounded-lg border border-blue-500/30 bg-blue-500/10 px-2 py-1 font-mono text-[11px] text-blue-300"
                  >
                    <Wrench className="h-3 w-3" /> {t}
                  </span>
                ))}
              </div>
            </div>

            <div className="mt-4">
              <MarkdownText content={result.explanation} />
            </div>

            {(result.errors || []).length > 0 && (
              <div className="mt-4 space-y-1.5 rounded-xl border border-amber-500/30 bg-amber-950/30 p-3.5 text-xs text-amber-200">
                <p className="font-semibold text-amber-300">Execution Notices & Recoveries</p>
                {result.errors.map((errItem, idx) => (
                  <p key={idx}>
                    <span className="font-mono text-amber-300">[{errItem.stage}]</span>{' '}
                    {errItem.recovery || errItem.error}
                  </p>
                ))}
              </div>
            )}

            {(result.findings?.summary_points || []).length > 0 && (
              <div className="mt-5 rounded-xl border border-border bg-surface/70 p-4">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Key Calculated Findings
                </p>
                <ul className="space-y-1.5 text-xs text-slate-200">
                  {result.findings.summary_points.map((pt, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Tool Execution Trace */}
          <div className="fintech-card p-6">
            <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
              <Clock className="h-4 w-4 text-blue-400" /> Tool Execution Steps
            </h3>
            <div className="space-y-3">
              {(result.tool_trace || []).map((step) => (
                <div
                  key={step.step}
                  className="flex flex-col justify-between gap-2 rounded-xl border border-border bg-surface/80 p-3.5 sm:flex-row sm:items-center"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-blue-400">
                        Step {step.step}
                      </span>
                      <span className="font-mono text-xs font-semibold text-white">{step.tool}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          step.status === 'success'
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : 'bg-rose-500/15 text-rose-300'
                        }`}
                      >
                        {step.status}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-300">{step.output_summary}</p>
                  </div>
                  <span className="shrink-0 font-mono text-[11px] text-slate-400">
                    {step.duration_ms} ms
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Human-in-the-loop Confirmation OR Verified Results */}
          {result.status === 'awaiting_approval' && (result.planned_actions || []).length > 0 && (
            <div className="fintech-card border-amber-500/40 p-6">
              <div className="mb-4 flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-amber-400" />
                <div>
                  <h3 className="text-base font-semibold text-white">
                    Action Plan — Confirmation Required
                  </h3>
                  <p className="text-xs text-slate-400">
                    Approve, customize budget amounts, or decline before writing to SQLite.
                  </p>
                </div>
              </div>

              <div className="space-y-3">
                {result.planned_actions.map((act) => {
                  const dec = decisions[act.action_index] || { approved: true };
                  return (
                    <div
                      key={act.action_index}
                      className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-3.5 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <label className="flex flex-1 cursor-pointer items-start gap-3">
                        <input
                          type="checkbox"
                          checked={Boolean(dec.approved)}
                          onChange={(e) =>
                            setDecisions((prev) => ({
                              ...prev,
                              [act.action_index]: { ...dec, approved: e.target.checked },
                            }))
                          }
                          className="mt-1 h-4 w-4 rounded border-border bg-canvas text-blue-600"
                        />
                        <div>
                          <span className="rounded bg-blue-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-blue-300">
                            {act.type}
                          </span>
                          <p className="mt-1 text-xs text-slate-200">{act.description}</p>
                        </div>
                      </label>

                      {act.type === 'budget' && (
                        <div className="flex items-center gap-2">
                          <span className="text-xs text-slate-400">Limit (₹):</span>
                          <input
                            type="number"
                            min={1}
                            step={100}
                            value={dec.override_amount ?? act.amount}
                            onChange={(e) =>
                              setDecisions((prev) => ({
                                ...prev,
                                [act.action_index]: {
                                  ...dec,
                                  override_amount: e.target.value,
                                },
                              }))
                            }
                            className="fintech-input w-28 py-1.5 font-mono text-xs"
                          />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              <div className="mt-5 flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={approving}
                  onClick={() => handleApproval(true)}
                  className="btn-primary"
                >
                  {approving ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4" />
                  )}
                  Approve & Execute Selected
                </button>
                <button
                  type="button"
                  disabled={approving}
                  onClick={() => handleApproval(false)}
                  className="btn-secondary"
                >
                  <XCircle className="h-4 w-4" /> Decline Plan
                </button>
              </div>
            </div>
          )}

          {(result.status === 'completed' || result.status === 'declined') && (
            <div className="fintech-card p-6">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-base font-semibold text-white">
                  Executed Actions & SQLite Verification
                </h3>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                    result.verification?.success
                      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                      : 'border-slate-500/30 bg-slate-800 text-slate-300'
                  }`}
                >
                  Verified: {String(Boolean(result.verification?.success))} (
                  {result.verification?.checked_actions ?? 0} checked)
                </span>
              </div>
              {(result.execution || []).length > 0 ? (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {result.execution.map((ex, i) => (
                    <div key={i} className="rounded-xl border border-border bg-surface p-3.5 text-xs">
                      <p className="font-semibold text-emerald-300">
                        Saved {ex.type} #{ex.id}
                      </p>
                      <p className="mt-1 text-slate-300">
                        {ex.category
                          ? `${ex.category}: ${formatInr(ex.monthly_limit, 2)}/mo`
                          : `${ex.title} (${ex.due_date})`}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No actions were persisted for this run.</p>
              )}
            </div>
          )}

          {/* Savings Plan Table */}
          {(result.report?.savings_suggestions || []).length > 0 && (
            <div className="fintech-card p-6">
              <h3 className="mb-3 text-base font-semibold text-white">Suggested Savings Plan</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-border text-[11px] uppercase text-slate-400">
                    <tr>
                      <th className="pb-2.5 pr-4">Category</th>
                      <th className="pb-2.5 pr-4">Type</th>
                      <th className="pb-2.5 pr-4 text-right">Current Avg</th>
                      <th className="pb-2.5 pr-4 text-right">Reduction</th>
                      <th className="pb-2.5 pr-4 text-right">Suggested Limit</th>
                      <th className="pb-2.5">Basis</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60">
                    {result.report.savings_suggestions.map((s) => (
                      <tr key={s.category}>
                        <td className="py-2.5 pr-4 font-medium text-white">{s.category}</td>
                        <td className="py-2.5 pr-4 text-slate-300">{s.category_type}</td>
                        <td className="py-2.5 pr-4 text-right font-mono">
                          {formatInr(s.current_monthly_avg, 2)}
                        </td>
                        <td className="py-2.5 pr-4 text-right font-mono text-emerald-400">
                          -{formatInr(s.monthly_reduction_target, 2)}
                        </td>
                        <td className="py-2.5 pr-4 text-right font-mono text-blue-300">
                          {formatInr(s.suggested_monthly_budget, 2)}
                        </td>
                        <td className="py-2.5 text-slate-400">{s.basis}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
