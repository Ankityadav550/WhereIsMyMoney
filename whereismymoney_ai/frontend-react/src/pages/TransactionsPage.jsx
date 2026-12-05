import React, { useEffect, useMemo, useState } from 'react';
import { Search, Download, ArrowUpRight, ArrowDownRight, RotateCcw } from 'lucide-react';
import { getTransactions, updateTransactionCategory } from '../services/api';
import { useApiData } from '../hooks/useApiData';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';
import { MetricSkeleton, TableSkeleton } from '../components/Skeleton';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';
import { KpiCard } from '../components/KpiCard';

const STANDARD_CATEGORIES = [
  'Food & Dining',
  'Transport',
  'Shopping',
  'Bills & Utilities',
  'Entertainment',
  'Health',
  'Income',
  'Groceries',
  'Rent',
  'Other',
];

export function TransactionsPage({ refreshTick, onDataChanged }) {
  const { showToast } = useToast();
  const { data, loading, error, refresh } = useApiData(getTransactions, [refreshTick]);
  const [search, setSearch] = useState('');
  const [direction, setDirection] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [page, setPage] = useState(1);
  const [savingId, setSavingId] = useState(null);
  const pageSize = 50;

  const rows = data || [];

  const categories = useMemo(() => {
    const set = new Set([...STANDARD_CATEGORIES, ...rows.map((r) => r.category).filter(Boolean)]);
    return Array.from(set).sort();
  }, [rows]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rows.filter((r) => {
      if (direction !== 'all' && r.direction !== direction) return false;
      if (categoryFilter !== 'all' && r.category !== categoryFilter) return false;
      if (!q) return true;
      return (
        String(r.description || '').toLowerCase().includes(q) ||
        String(r.merchant || '').toLowerCase().includes(q) ||
        String(r.reference_number || '').toLowerCase().includes(q)
      );
    });
  }, [rows, search, direction, categoryFilter]);

  const totals = useMemo(() => {
    let inc = 0;
    let exp = 0;
    for (const r of filtered) {
      if (r.direction === 'income') inc += Number(r.amount || 0);
      else exp += Number(r.amount || 0);
    }
    return { inc, exp, net: inc - exp };
  }, [filtered]);

  useEffect(() => {
    setPage(1);
  }, [search, direction, categoryFilter, refreshTick]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pageRows = useMemo(
    () => filtered.slice((safePage - 1) * pageSize, safePage * pageSize),
    [filtered, safePage]
  );

  const handleCategoryChange = async (txId, newCat) => {
    setSavingId(txId);
    try {
      await updateTransactionCategory(txId, newCat);
      showToast('success', 'Category updated', `Transaction #${txId} set to ${newCat}`);
      refresh();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      showToast('error', 'Update failed', extractApiError(err).message);
    } finally {
      setSavingId(null);
    }
  };

  const exportCsv = () => {
    const header = ['date', 'merchant', 'category', 'direction', 'amount', 'reference_number', 'description'];
    const csvLines = [
      header.join(','),
      ...filtered.map((r) =>
        header
          .map((k) => `"${String(r[k] ?? '').replaceAll('"', '""')}"`)
          .join(',')
      ),
    ];
    const blob = new Blob([csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'whereismymoney_transactions.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (error) return <ErrorBanner message={error} onRetry={refresh} />;
  if (loading) {
    return (
      <div className="space-y-6">
        <MetricSkeleton count={4} />
        <TableSkeleton rows={8} />
      </div>
    );
  }
  if (!rows.length) return <EmptyState />;

  return (
    <div className="space-y-6">
      <div className="fintech-card flex flex-col gap-3 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search merchant, description, or reference..."
              className="fintech-input pl-9"
            />
          </div>

          <div className="flex rounded-xl border border-border bg-surface p-1 text-xs">
            {[
              ['all', 'All'],
              ['expense', 'Expenses'],
              ['income', 'Income'],
            ].map(([val, lbl]) => (
              <button
                key={val}
                type="button"
                onClick={() => setDirection(val)}
                className={`rounded-lg px-3 py-1.5 font-medium transition ${
                  direction === val ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="fintech-input w-auto min-w-[160px]"
            aria-label="Filter by category"
          >
            <option value="all">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <button type="button" onClick={exportCsv} className="btn-secondary shrink-0 text-xs">
          <Download className="h-4 w-4" /> Export CSV
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard title="Matching Transactions" value={filtered.length.toLocaleString('en-IN')} />
        <KpiCard title="Filtered Income" value={formatInr(totals.inc, 2)} />
        <KpiCard title="Filtered Expenses" value={formatInr(totals.exp, 2)} />
        <KpiCard
          title="Filtered Net"
          value={formatInr(totals.net, 2)}
          deltaTone={totals.net >= 0 ? 'positive' : 'negative'}
        />
      </div>

      <div className="fintech-card overflow-hidden p-5">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-3 py-10 text-center">
            <p className="text-sm font-medium text-slate-300">
              No transactions match your current search or filters.
            </p>
            <button
              type="button"
              onClick={() => {
                setSearch('');
                setDirection('all');
                setCategoryFilter('all');
              }}
              className="btn-secondary py-1.5 text-xs"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Reset Filters
            </button>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-[11px] uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="pb-3 pr-4">Date</th>
                    <th className="pb-3 pr-4">Merchant</th>
                    <th className="pb-3 pr-4">Description</th>
                    <th className="pb-3 pr-4">Category</th>
                    <th className="pb-3 pr-4">Ref / UTR</th>
                    <th className="pb-3 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {pageRows.map((tx) => (
                    <tr key={tx.id} className="hover:bg-elevated/40">
                      <td className="whitespace-nowrap py-3 pr-4 font-mono text-slate-400">
                        {tx.date}
                      </td>
                      <td className="py-3 pr-4 font-medium text-slate-100">{tx.merchant}</td>
                      <td className="max-w-xs truncate py-3 pr-4 text-slate-400" title={tx.description}>
                        {tx.description}
                      </td>
                      <td className="py-3 pr-4">
                        <select
                          value={tx.category}
                          disabled={savingId === tx.id}
                          onChange={(e) => handleCategoryChange(tx.id, e.target.value)}
                          className="rounded-lg border border-border bg-surface px-2 py-1 text-xs text-slate-200 focus:border-blue-500 focus:outline-none"
                          aria-label={`Category for ${tx.merchant}`}
                        >
                          {categories.map((c) => (
                            <option key={c} value={c}>
                              {c}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="whitespace-nowrap py-3 pr-4 font-mono text-[11px] text-slate-500">
                        {tx.reference_number || '—'}
                      </td>
                      <td className="whitespace-nowrap py-3 text-right font-mono font-semibold">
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

            {filtered.length > pageSize && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3 text-xs text-slate-400">
                <span>
                  Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, filtered.length)} of{' '}
                  {filtered.length}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="btn-secondary px-3 py-1 text-xs"
                  >
                    Previous
                  </button>
                  <span className="font-mono text-slate-300">
                    {safePage} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="btn-secondary px-3 py-1 text-xs"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
