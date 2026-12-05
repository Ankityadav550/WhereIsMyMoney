import React, { useEffect, useRef, useState } from 'react';
import { Upload, FileSpreadsheet, CheckCircle2, AlertTriangle, Loader2, X } from 'lucide-react';
import { getSettings, inspectStatement, uploadStatement } from '../services/api';
import { extractApiError, formatInr } from '../utils/format';
import { useToast } from '../context/ToastContext';

export function SidebarUploader({ refreshTick = 0, onImported }) {
  const { showToast } = useToast();
  const fileInputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [mode, setMode] = useState('replace');
  const [modeTouched, setModeTouched] = useState(false);

  useEffect(() => {
    setModeTouched(false);
  }, [refreshTick]);

  useEffect(() => {
    let active = true;
    getSettings()
      .then((s) => {
        if (active && !modeTouched && (s?.import_mode === 'replace' || s?.import_mode === 'append')) {
          setMode(s.import_mode);
        }
      })
      .catch(() => {
        // Keep default mode if settings cannot be fetched yet
      });
    return () => {
      active = false;
    };
  }, [refreshTick, modeTouched]);

  const [uploading, setUploading] = useState(false);
  const [summary, setSummary] = useState(null);
  const [errorInfo, setErrorInfo] = useState(null);
  const [selectedSheet, setSelectedSheet] = useState('');
  const [mapping, setMapping] = useState({
    date: '',
    description: '',
    amount: '',
    debit: '',
    credit: '',
    type: '',
  });

  const handleFileChange = (e) => {
    const picked = e.target.files?.[0] || null;
    setFile(picked);
    setSummary(null);
    setErrorInfo(null);
    setSelectedSheet('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const clearSelectedFile = () => {
    setFile(null);
    setSummary(null);
    setErrorInfo(null);
    setSelectedSheet('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const submitUpload = async (customMapping = null, sheetOverride = null) => {
    if (!file) return;
    setUploading(true);
    setErrorInfo(null);
    try {
      const cleanMap = customMapping
        ? Object.fromEntries(Object.entries(customMapping).filter(([, v]) => Boolean(v)))
        : null;
      const res = await uploadStatement(file, {
        mapping: cleanMap && Object.keys(cleanMap).length ? cleanMap : null,
        sheetName: sheetOverride || selectedSheet || null,
        mode,
      });
      setSummary(res);
      setErrorInfo(null);
      showToast(
        'success',
        'Statement imported',
        `${res.imported_count} transactions imported (${res.detected_format})`
      );
      if (onImported) onImported(res);
    } catch (err) {
      const { message, payload } = extractApiError(err);
      setSummary(null);
      const info = payload && typeof payload === 'object' ? { ...payload, detail: message } : { detail: message };
      setErrorInfo(info);
      if (info.selected_sheet) setSelectedSheet(info.selected_sheet);
      if (info.detected_mapping) {
        setMapping({
          date: info.detected_mapping.date || '',
          description: info.detected_mapping.description || '',
          amount: info.detected_mapping.amount || '',
          debit: info.detected_mapping.debit || '',
          credit: info.detected_mapping.credit || '',
          type: info.detected_mapping.type || '',
        });
      }
      showToast('error', 'Import failed', message);
    } finally {
      setUploading(false);
    }
  };

  const handleSheetInspect = async (sheet) => {
    if (!file || !sheet) return;
    setUploading(true);
    try {
      const insp = await inspectStatement(file, sheet);
      setSelectedSheet(insp.selected_sheet || sheet);
      setErrorInfo((prev) => ({
        ...(prev || {}),
        detected_columns: insp.detected_columns || [],
        detected_mapping: insp.detected_mapping || {},
        selected_sheet: insp.selected_sheet,
      }));
      const dm = insp.detected_mapping || {};
      setMapping({
        date: dm.date || '',
        description: dm.description || '',
        amount: dm.amount || '',
        debit: dm.debit || '',
        credit: dm.credit || '',
        type: dm.type || '',
      });
    } catch (err) {
      showToast('error', 'Sheet inspection failed', extractApiError(err).message);
    } finally {
      setUploading(false);
    }
  };

  const cols = errorInfo?.detected_columns || [];
  const sheets = errorInfo?.sheets || [];

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Statement Import
        </span>
        <FileSpreadsheet className="h-4 w-4 text-blue-400" />
      </div>

      <div className="relative">
        <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-border bg-canvas/70 px-3 py-3 text-center transition hover:border-blue-500/60 hover:bg-elevated/40">
          <Upload className="mb-1.5 h-5 w-5 text-slate-400" />
          <span className="max-w-full truncate px-4 text-xs font-medium text-slate-200">
            {file ? file.name : 'Choose CSV, Excel, or PDF'}
          </span>
          <span className="mt-0.5 text-[11px] text-slate-500">Paytm / Bank · Max 10 MB</span>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx,.xls,.pdf"
            onChange={handleFileChange}
            className="hidden"
          />
        </label>
        {file && (
          <button
            type="button"
            onClick={clearSelectedFile}
            title="Clear selected file"
            aria-label="Clear selected file"
            className="absolute right-2 top-2 rounded-md p-1 text-slate-400 hover:bg-elevated hover:text-slate-200"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-1 rounded-xl border border-border bg-canvas p-1 text-xs">
        <button
          type="button"
          onClick={() => {
            setModeTouched(true);
            setMode('replace');
          }}
          className={`rounded-lg py-1.5 font-medium transition ${
            mode === 'replace' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Replace
        </button>
        <button
          type="button"
          onClick={() => {
            setModeTouched(true);
            setMode('append');
          }}
          className={`rounded-lg py-1.5 font-medium transition ${
            mode === 'append' ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Append
        </button>
      </div>

      <button
        type="button"
        disabled={!file || uploading}
        onClick={() => submitUpload()}
        className="btn-primary w-full py-2 text-xs"
      >
        {uploading ? (
          <>
            <Loader2 className="h-3.5 w-3.5 animate-spin" /> Importing...
          </>
        ) : (
          <>
            <Upload className="h-3.5 w-3.5" /> Import statement
          </>
        )}
      </button>

      {summary && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/40 p-3 text-xs text-emerald-100">
          <div className="flex items-center gap-1.5 font-semibold text-emerald-300">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            Imported {summary.imported_count} rows
          </div>
          <div className="mt-1.5 space-y-0.5 text-[11px] text-emerald-200/85">
            <p>Format: {summary.detected_format}</p>
            {summary.sheet_name && <p>Sheet: {summary.sheet_name}</p>}
            <p>Skipped rows: {summary.skipped_rows}</p>
            {summary.import_mode === 'append' && (
              <p>Duplicates skipped: {summary.duplicate_skipped}</p>
            )}
            <p>Income: {formatInr(summary.total_income, 2)}</p>
            <p>Expenses: {formatInr(summary.total_expense, 2)}</p>
          </div>
        </div>
      )}

      {errorInfo && (
        <div className="space-y-2.5 rounded-xl border border-rose-500/40 bg-rose-950/40 p-3 text-xs text-rose-100">
          <div className="flex items-start gap-1.5 font-medium text-rose-300">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorInfo.detail}</span>
          </div>

          {sheets.length > 1 && (
            <div className="space-y-1.5">
              <label className="block text-[11px] text-slate-300">Excel sheet</label>
              <div className="flex gap-1.5">
                <select
                  value={selectedSheet}
                  onChange={(e) => setSelectedSheet(e.target.value)}
                  className="fintech-input py-1.5 text-xs"
                >
                  {sheets.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => handleSheetInspect(selectedSheet)}
                  className="btn-secondary shrink-0 px-2.5 py-1.5 text-xs"
                >
                  Load
                </button>
              </div>
            </div>
          )}

          {cols.length > 0 && (
            <div className="space-y-2 border-t border-rose-500/20 pt-2">
              <p className="text-[11px] font-semibold text-slate-200">Manual Column Mapping</p>
              <p className="text-[11px] text-slate-400">Detected: {cols.join(', ')}</p>
              {[
                ['Date column', 'date'],
                ['Description column', 'description'],
                ['Amount (single)', 'amount'],
                ['Debit column', 'debit'],
                ['Credit column', 'credit'],
                ['Type column', 'type'],
              ].map(([label, key]) => (
                <div key={key}>
                  <label className="mb-0.5 block text-[11px] text-slate-300">{label}</label>
                  <select
                    value={mapping[key]}
                    onChange={(e) => setMapping((prev) => ({ ...prev, [key]: e.target.value }))}
                    className="fintech-input py-1 text-xs"
                  >
                    <option value="">(None)</option>
                    {cols.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
              <button
                type="button"
                disabled={uploading}
                onClick={() => submitUpload(mapping, selectedSheet)}
                className="btn-primary w-full py-1.5 text-xs"
              >
                Import with mapping
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
