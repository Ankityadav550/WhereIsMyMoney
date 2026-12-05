import React from 'react';
import { Check, X } from 'lucide-react';

export function getPasswordChecks(password = '') {
  return [
    { ok: password.length >= 8, label: 'At least 8 characters' },
    { ok: /[A-Z]/.test(password), label: 'One uppercase letter' },
    { ok: /[a-z]/.test(password), label: 'One lowercase letter' },
    { ok: /\d/.test(password), label: 'One number' },
    { ok: /[^A-Za-z0-9]/.test(password), label: 'One special character' },
  ];
}

export function PasswordStrengthChecklist({ password }) {
  const checks = getPasswordChecks(password);
  return (
    <div className="mt-2 grid grid-cols-2 gap-1.5 rounded-xl border border-border bg-surface/80 p-2.5 text-[11px]">
      {checks.map((c) => (
        <div
          key={c.label}
          className={`flex items-center gap-1.5 ${c.ok ? 'text-emerald-400' : 'text-slate-500'}`}
        >
          {c.ok ? <Check className="h-3 w-3 shrink-0" /> : <X className="h-3 w-3 shrink-0" />}
          <span>{c.label}</span>
        </div>
      ))}
    </div>
  );
}
