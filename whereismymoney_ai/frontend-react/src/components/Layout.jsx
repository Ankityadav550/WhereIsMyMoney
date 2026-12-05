import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  ReceiptText,
  BrainCircuit,
  LineChart,
  Repeat,
  Wallet,
  PiggyBank,
  Activity,
  Settings,
  Menu,
  X,
  Sparkles,
  UserCircle2,
  LogOut,
} from 'lucide-react';
import { getHealth } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { SidebarUploader } from './SidebarUploader';

const NAV_GROUPS = [
  {
    label: 'Workspace',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard },
      { to: '/transactions', label: 'Transactions', icon: ReceiptText },
    ],
  },
  {
    label: 'AI & Intelligence',
    items: [
      { to: '/investigator', label: 'AI Investigator', icon: BrainCircuit },
      { to: '/insights', label: 'Spending Intelligence', icon: LineChart },
      { to: '/subscriptions', label: 'Subscriptions', icon: Repeat },
    ],
  },
  {
    label: 'Planning & Governance',
    items: [
      { to: '/budgets', label: 'Budget Planner', icon: Wallet },
      { to: '/goals', label: 'Savings Goals', icon: PiggyBank },
      { to: '/agent-activity', label: 'Agent Activity', icon: Activity },
      { to: '/settings', label: 'Settings', icon: Settings },
      { to: '/profile', label: 'Profile', icon: UserCircle2 },
    ],
  },
];

const ALL_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export function Layout({ refreshTick, onDataChanged }) {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState({ status: 'checking', groq_configured: false });
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((res) => {
        if (active) setHealth(res);
      })
      .catch(() => {
        if (active) setHealth({ status: 'offline', groq_configured: false });
      });
    return () => {
      active = false;
    };
  }, [refreshTick]);

  const activeItem = ALL_ITEMS.find((i) => i.to === location.pathname) || ALL_ITEMS[0];

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.title = `${activeItem.label} · WhereIsMyMoney AI`;
    }
  }, [activeItem.label]);

  const SidebarBody = (
    <div className="flex h-full flex-col overflow-y-auto px-4 py-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 text-white shadow-md shadow-blue-950/60">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-white">WhereIsMyMoney</p>
            <p className="text-[11px] text-slate-400">Agentic FinTech AI</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-elevated lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="mt-4 flex items-center gap-2 rounded-xl border border-border bg-canvas/70 px-3 py-2 text-xs">
        <span
          className={`h-2 w-2 rounded-full ${
            health.status === 'ok'
              ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]'
              : health.status === 'checking'
              ? 'bg-amber-400'
              : 'bg-rose-500'
          }`}
        />
        <span className="font-medium text-slate-200">
          {health.status === 'ok'
            ? health.groq_configured
              ? 'Backend + Groq AI Online'
              : 'Backend Online (Local AI)'
            : health.status === 'checking'
            ? 'Checking backend...'
            : 'Backend Offline'}
        </span>
      </div>

      <nav className="mt-6 flex-1 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {group.label}
            </p>
            <div className="space-y-1">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/'}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                        isActive
                          ? 'bg-blue-600/20 text-blue-300 ring-1 ring-blue-500/40'
                          : 'text-slate-400 hover:bg-elevated/70 hover:text-slate-100'
                      }`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="mt-6 border-t border-border pt-4">
        <SidebarUploader refreshTick={refreshTick} onImported={onDataChanged} />
      </div>

      <div className="mt-5 border-t border-border pt-4">
        <div className="flex items-center justify-between gap-2 rounded-xl border border-border bg-canvas/80 p-2.5">
          <NavLink to="/profile" className="flex min-w-0 flex-1 items-center gap-2.5">
            <UserCircle2 className="h-7 w-7 shrink-0 text-blue-400" />
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-white">
                {user?.full_name || 'User'}
              </p>
              <p className="truncate text-[11px] text-slate-400">{user?.email || ''}</p>
            </div>
          </NavLink>
          <button
            type="button"
            onClick={logout}
            title="Sign out"
            aria-label="Sign out"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-500/15 hover:text-rose-300"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-72 shrink-0 border-r border-border bg-surface lg:block">
        <div className="sticky top-0 h-screen">{SidebarBody}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-50 w-72 border-r border-border bg-surface">
            {SidebarBody}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-border bg-canvas/85 px-4 py-3.5 backdrop-blur-md sm:px-7">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-xl border border-border bg-card p-2 text-slate-300 hover:bg-elevated lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white sm:text-xl">
                {activeItem.label}
              </h1>
              <p className="text-xs text-slate-400">
                Local-first personal finance intelligence · INR (₹)
              </p>
            </div>
          </div>
          <div className="hidden items-center gap-2 sm:flex">
            <span className="rounded-full border border-border bg-card px-3 py-1 text-xs text-slate-400">
              Demo / Redacted Data Safe
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-7">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
