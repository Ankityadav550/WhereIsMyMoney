import React from 'react';
import { UploadCloud } from 'lucide-react';

export function EmptyState({
  title = 'No transactions imported yet',
  description = 'Upload a Paytm Excel statement, CSV, Excel, or PDF statement from the sidebar to unlock real-time dashboards and AI investigations.',
}) {
  return (
    <div className="fintech-card flex flex-col items-center justify-center px-6 py-14 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-blue-500/30 bg-blue-500/10 text-blue-400">
        <UploadCloud className="h-7 w-7" />
      </div>
      <h3 className="text-lg font-semibold text-slate-100">{title}</h3>
      <p className="mt-2 max-w-md text-sm text-slate-400">{description}</p>
    </div>
  );
}
