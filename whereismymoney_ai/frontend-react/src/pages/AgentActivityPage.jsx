import React, { useState } from 'react';
import { Activity, CheckCircle2, Clock, Wrench, AlertTriangle } from 'lucide-react';
import { getActions, getAgentRuns } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { formatInr } from '../utils/format';
import { KpiCard } from '../components/KpiCard';
import { MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { ErrorBanner } from '../components/ErrorBanner';
import { MarkdownText } from '../components/MarkdownText';

export function AgentActivityPage({ refreshTick }) {
  const { data: runs, loading, error, refresh } = useApiData(() => getAgentRuns(50), [refreshTick]);
  const { data: actions, error: actionsError } = useApiData(getActions, [refreshTick]);
  const [selectedId, setSelectedId] = useState(null);

  if (error) return <ErrorBanner message={error} onRetry={refresh} />;
  if (loading) {
    return (
      <div className="space-y-6">
        <MetricSkeleton count={4} />
        <TableSkeleton />
      </div>
    );
  }

  const runList = runs || [];
  const activeRun = runList.find((r) => r.id === selectedId) || runList[0] || null;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard title="Total Agent Runs" value={String(runList.length)} icon={Activity} />
        <KpiCard
          title="Completed & Verified"
          value={String(runList.filter((r) => r.status === 'completed').length)}
          icon={CheckCircle2}
          iconTone="emerald"
        />
        <KpiCard
          title="Awaiting Approval"
          value={String(runList.filter((r) => r.status === 'awaiting_approval').length)}
          icon={Clock}
          iconTone="amber"
        />
        <KpiCard
          title="Recoveries / Errors"
          value={String(runList.reduce((acc, r) => acc + (r.errors?.length || 0), 0))}
          icon={AlertTriangle}
          iconTone="rose"
        />
      </div>

      {!activeRun ? (
        <div className="fintech-card p-8 text-center text-sm text-slate-400">
          No agent investigations have been recorded yet. Run one from the AI Investigator page.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Run Selector List */}
          <div className="fintech-card space-y-2 p-4">
            <p className="px-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Investigation History
            </p>
            <div className="max-h-[540px] space-y-2 overflow-y-auto pr-1">
              {runList.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => setSelectedId(r.id)}
                  className={`w-full rounded-xl border p-3 text-left text-xs transition ${
                    activeRun.id === r.id
                      ? 'border-blue-500/60 bg-blue-600/15 text-white'
                      : 'border-border bg-surface text-slate-300 hover:bg-elevated'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-blue-300">Run #{r.id}</span>
                    <span className="rounded bg-canvas px-1.5 py-0.5 text-[10px] uppercase">
                      {r.status}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 font-medium">{r.goal}</p>
                  <p className="mt-1 text-[11px] text-slate-500">{r.created_at}</p>
                </button>
              ))}
            </div>
          </div>

          {/* Selected Run Details */}
          <div className="space-y-5 lg:col-span-2">
            <div className="fintech-card p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
                <div>
                  <h2 className="text-base font-semibold text-white">
                    Run #{activeRun.id} · {activeRun.mode}
                  </h2>
                  <p className="text-xs text-slate-400">
                    Goal: {activeRun.goal} (Target: {formatInr(activeRun.monthly_savings_goal, 2)})
                  </p>
                </div>
                <span className="rounded-full border border-border bg-surface px-3 py-1 text-xs font-semibold text-slate-200">
                  {activeRun.status}
                </span>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {(activeRun.selected_tools || []).map((t) => (
                  <span
                    key={t}
                    className="inline-flex items-center gap-1 rounded-lg border border-blue-500/30 bg-blue-500/10 px-2 py-0.5 font-mono text-[11px] text-blue-300"
                  >
                    <Wrench className="h-3 w-3" /> {t}
                  </span>
                ))}
              </div>

              {activeRun.explanation && (
                <div className="mt-4">
                  <MarkdownText content={activeRun.explanation} compact />
                </div>
              )}
            </div>

            {/* Tool Timeline */}
            <div className="fintech-card p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">Tool Execution Timeline</h3>
              <div className="space-y-2.5">
                {(activeRun.tool_trace || []).map((step) => (
                  <details
                    key={step.step}
                    className="rounded-xl border border-border bg-surface p-3 text-xs"
                  >
                    <summary className="flex cursor-pointer items-center justify-between font-medium text-slate-100">
                      <span>
                        Step {step.step}: <code className="text-blue-300">{step.tool}</code> —{' '}
                        {step.output_summary}
                      </span>
                      <span className="font-mono text-[11px] text-slate-400">
                        {step.duration_ms} ms
                      </span>
                    </summary>
                    <div className="mt-3 space-y-2 border-t border-border pt-2">
                      <p className="text-[11px] font-semibold text-slate-400">Input</p>
                      <pre className="overflow-x-auto rounded-lg bg-canvas p-2 font-mono text-[11px] text-slate-300">
                        {JSON.stringify(step.input, null, 2)}
                      </pre>
                      <p className="text-[11px] font-semibold text-slate-400">Output</p>
                      <pre className="max-h-48 overflow-auto rounded-lg bg-canvas p-2 font-mono text-[11px] text-slate-300">
                        {JSON.stringify(step.output, null, 2)}
                      </pre>
                    </div>
                  </details>
                ))}
              </div>
            </div>

            {/* Approvals, Verification, Errors */}
            <div className="fintech-card space-y-4 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white">
                  Planned, Approved & Verified Actions
                </h3>
                <span
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                    activeRun.verification?.success
                      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                      : activeRun.status === 'awaiting_approval'
                      ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                      : 'border-slate-500/30 bg-slate-800 text-slate-300'
                  }`}
                >
                  {activeRun.verification?.success
                    ? `Verified (${activeRun.verification?.verified_count ?? activeRun.verification?.checked_actions ?? 0}/${activeRun.verification?.checked_actions ?? 0})`
                    : activeRun.status === 'awaiting_approval'
                    ? 'Awaiting Approval'
                    : activeRun.status}
                </span>
              </div>

              {(activeRun.errors || []).length > 0 && (
                <div className="space-y-1 rounded-xl border border-amber-500/30 bg-amber-950/30 p-3 text-xs text-amber-200">
                  <p className="font-semibold text-amber-300">Recovery & Fallback Notices</p>
                  {activeRun.errors.map((errItem, idx) => (
                    <p key={idx}>
                      <span className="font-mono text-amber-300">[{errItem.stage}]</span>{' '}
                      {errItem.recovery || errItem.error}
                    </p>
                  ))}
                </div>
              )}

              {(activeRun.executed_actions || []).length > 0 ? (
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {activeRun.executed_actions.map((ex, i) => (
                    <div key={i} className="rounded-xl border border-emerald-500/25 bg-surface p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-emerald-300">
                          {ex.type} #{ex.id}
                        </span>
                        <span className="text-[11px] text-emerald-400">Verified in SQLite</span>
                      </div>
                      <p className="mt-1.5 font-medium text-slate-100">
                        {ex.category
                          ? `${ex.category}: ${formatInr(ex.monthly_limit, 2)}/mo`
                          : `${ex.title} (${ex.due_date})`}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (activeRun.planned_actions || []).length > 0 ? (
                <div className="space-y-2">
                  {activeRun.planned_actions.map((act) => (
                    <div key={act.action_index} className="rounded-xl border border-border bg-surface p-3 text-xs">
                      <span className="rounded bg-blue-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-blue-300">
                        {act.type}
                      </span>
                      <p className="mt-1 text-slate-200">{act.description}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No actions recorded for this run.</p>
              )}

              <details className="rounded-xl border border-border bg-surface/60 p-3 text-xs">
                <summary className="cursor-pointer font-medium text-slate-400 hover:text-slate-200">
                  Inspect Raw Verification Payload
                </summary>
                <pre className="mt-2 max-h-56 overflow-auto rounded-lg bg-canvas p-3 font-mono text-[11px] text-slate-300">
                  {JSON.stringify(
                    {
                      planned_actions: activeRun.planned_actions,
                      approved_actions: activeRun.approved_actions,
                      executed_actions: activeRun.executed_actions,
                      verification: activeRun.verification,
                      errors: activeRun.errors,
                    },
                    null,
                    2
                  )}
                </pre>
              </details>
            </div>
          </div>
        </div>
      )}

      {actionsError && <ErrorBanner message={actionsError} />}

      {(actions || []).length > 0 && (
        <div className="fintech-card p-5">
          <h3 className="mb-3 text-base font-semibold text-white">Action Audit History</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="pb-2.5 pr-4">ID</th>
                  <th className="pb-2.5 pr-4">Type</th>
                  <th className="pb-2.5 pr-4">Description</th>
                  <th className="pb-2.5 pr-4">Status</th>
                  <th className="pb-2.5">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {actions.slice(0, 25).map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-4 font-mono text-slate-400">#{a.id}</td>
                    <td className="py-2 pr-4 font-medium text-blue-300">{a.action_type}</td>
                    <td className="py-2 pr-4 text-slate-200">{a.description}</td>
                    <td className="py-2 pr-4 text-emerald-300">{a.status}</td>
                    <td className="py-2 font-mono text-slate-500">{a.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
