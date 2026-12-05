import React from 'react';

export function MetricSkeleton({ count = 4 }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="fintech-card animate-pulse p-5">
          <div className="h-3.5 w-24 rounded bg-elevated" />
          <div className="mt-3 h-7 w-32 rounded bg-elevated" />
          <div className="mt-2 h-3 w-20 rounded bg-elevated/70" />
        </div>
      ))}
    </div>
  );
}

export function CardSkeleton({ height = 'h-72' }) {
  return (
    <div className={`fintech-card animate-pulse p-5 ${height}`}>
      <div className="h-4 w-40 rounded bg-elevated" />
      <div className="mt-2 h-3 w-56 rounded bg-elevated/70" />
      <div className="mt-6 h-44 w-full rounded-xl bg-elevated/60" />
    </div>
  );
}

export function TableSkeleton({ rows = 6 }) {
  return (
    <div className="fintech-card animate-pulse p-5">
      <div className="mb-4 h-4 w-44 rounded bg-elevated" />
      <div className="space-y-3">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-9 w-full rounded-lg bg-elevated/70" />
        ))}
      </div>
    </div>
  );
}
