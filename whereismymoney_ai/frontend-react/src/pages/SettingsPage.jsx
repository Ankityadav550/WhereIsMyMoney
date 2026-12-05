import React, { useEffect, useMemo, useState } from 'react';
import { Server, Shield, Save } from 'lucide-react';
import { getBudgets, getHealth, getImportHistory, getSettings, getTransactions, updateSettings } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';
import { CardSkeleton } from '../components/Skeleton';
import { ErrorBanner } from '../components/ErrorBanner';

const ALL_CATEGORIES = [
  'Bills & Utilities',
  'Health',
  'Medical',
  'Transport',
  'Groceries',
  'Rent',
  'Education',
  'Food & Dining',
  'Shopping',
  'Entertainment',
  'Other',
];

export function SettingsPage({ refreshTick, onDataChanged }) {
  const { showToast } = useToast();
  const { data: health } = useApiData(getHealth, [refreshTick]);
  const { data: settings, loading, error, refresh } = useApiData(getSettings, [refreshTick]);
  const { data: imports } = useApiData(getImportHistory, [refreshTick]);
  const { data: txns } = useApiData(getTransactions, [refreshTick]);
  const { data: budgets } = useApiData(getBudgets, [refreshTick]);

  const [defaultGoal, setDefaultGoal] = useState(3000);
  const [importMode, setImportMode] = useState('replace');
  const [essentials, setEssentials] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (settings) {
      setDefaultGoal(Number(settings.default_savings_goal ?? 3000));
      setImportMode(settings.import_mode || 'replace');
      setEssentials(settings.essential_categories || []);
    }
  }, [settings]);

  const availableCategories = useMemo(() => {
    const merged = new Set([
      ...ALL_CATEGORIES,
      ...(txns || [])
        .filter((t) => t.direction !== 'income')
        .map((t) => t.category)
        .filter(Boolean),
      ...(budgets || []).map((b) => b.category).filter(Boolean),
      ...essentials,
    ]);
    return Array.from(merged).sort();
  }, [txns, budgets, essentials]);

  const toggleEssential = (cat) => {
    setEssentials((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await updateSettings({
        default_savings_goal: Number(defaultGoal),
        import_mode: importMode,
        essential_categories: essentials,
      });
      showToast('success', 'Settings saved');
      refresh();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Save failed', extractApiError(err).message);
    } finally {
      setSaving(false);
    }
  };

  if (error) return <ErrorBanner message={error} onRetry={refresh} />;
  if (loading) return <CardSkeleton />;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="fintech-card space-y-4 p-6">
          <div className="flex items-center gap-2.5">
            <Server className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-base font-semibold text-white">Runtime & AI Configuration</h2>
              <p className="text-xs text-slate-400">API keys remain strictly on the FastAPI backend</p>
            </div>
          </div>

          <div className="space-y-3 rounded-xl border border-border bg-surface p-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">FastAPI Status</span>
              <span className="font-semibold text-emerald-400">
                {(health?.status || 'ok').toUpperCase()}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Groq LLM Integration</span>
              <span className={settings?.groq_configured ? 'text-emerald-400' : 'text-blue-300'}>
                {settings?.groq_configured
                  ? `Configured (${settings.groq_model})`
                  : 'Not configured (Deterministic LangGraph)'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Storage Engine</span>
              <span className="font-mono text-slate-200">SQLite</span>
            </div>
          </div>

          <div className="flex items-start gap-2 rounded-xl border border-blue-500/20 bg-blue-950/30 p-3.5 text-xs text-blue-200">
            <Shield className="mt-0.5 h-4 w-4 shrink-0 text-blue-400" />
            <p>
              To enable Groq tool-calling, configure <code>GROQ_API_KEY</code> in the backend{' '}
              <code>.env</code> file. Keys are never sent to or stored in the React frontend.
            </p>
          </div>
        </div>

        <form onSubmit={handleSave} className="fintech-card space-y-4 p-6">
          <h2 className="text-base font-semibold text-white">Financial & Import Preferences</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-300">
              Default Monthly Savings Goal (₹)
            </label>
            <input
              type="number"
              min={0}
              step={500}
              value={defaultGoal}
              onChange={(e) => setDefaultGoal(e.target.value)}
              className="fintech-input font-mono"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-300">Default Import Mode</label>
            <select
              value={importMode}
              onChange={(e) => setImportMode(e.target.value)}
              className="fintech-input"
            >
              <option value="replace">Replace existing transactions</option>
              <option value="append">Append & skip duplicate transactions</option>
            </select>
          </div>

          <div>
            <label className="mb-2 block text-xs text-slate-300">
              Essential Categories (protected from aggressive savings cuts)
            </label>
            <div className="flex flex-wrap gap-2">
              {availableCategories.map((cat) => {
                const active = essentials.some((c) => c.toLowerCase() === cat.toLowerCase());
                return (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => toggleEssential(cat)}
                    className={`rounded-lg border px-2.5 py-1 text-xs transition ${
                      active
                        ? 'border-blue-500/50 bg-blue-600/20 text-blue-200'
                        : 'border-border bg-surface text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {cat}
                  </button>
                );
              })}
            </div>
          </div>

          <button type="submit" disabled={saving} className="btn-primary w-full">
            <Save className="h-4 w-4" /> Save Settings
          </button>
        </form>
      </div>

      <div className="fintech-card p-6">
        <h3 className="mb-3 text-base font-semibold text-white">Statement Import Audit Log</h3>
        {!(imports || []).length ? (
          <p className="text-xs text-slate-400">No imports recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-[11px] uppercase text-slate-400">
                <tr>
                  <th className="pb-2.5 pr-4">File</th>
                  <th className="pb-2.5 pr-4">Format</th>
                  <th className="pb-2.5 pr-4 text-right">Imported</th>
                  <th className="pb-2.5 pr-4 text-right">Skipped</th>
                  <th className="pb-2.5 pr-4 text-right">Income</th>
                  <th className="pb-2.5 pr-4 text-right">Expenses</th>
                  <th className="pb-2.5">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {imports.map((imp) => (
                  <tr key={imp.id}>
                    <td className="py-2.5 pr-4 font-medium text-white">{imp.filename}</td>
                    <td className="py-2.5 pr-4 text-slate-300">
                      {imp.detected_format}
                      {imp.sheet_name ? ` (${imp.sheet_name})` : ''}
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono">{imp.imported_count}</td>
                    <td className="py-2.5 pr-4 text-right font-mono">{imp.skipped_rows}</td>
                    <td className="py-2.5 pr-4 text-right font-mono text-emerald-400">
                      {formatInr(imp.total_income, 2)}
                    </td>
                    <td className="py-2.5 pr-4 text-right font-mono text-rose-400">
                      {formatInr(imp.total_expense, 2)}
                    </td>
                    <td className="py-2.5 font-mono text-slate-500">{imp.created_at}</td>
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
