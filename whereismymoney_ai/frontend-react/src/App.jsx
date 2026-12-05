import React, { useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ToastProvider } from './context/ToastContext';
import { Layout } from './components/Layout';
import { OverviewPage } from './pages/OverviewPage';
import { TransactionsPage } from './pages/TransactionsPage';
import { InvestigatorPage } from './pages/InvestigatorPage';
import { InsightsPage } from './pages/InsightsPage';
import { SubscriptionsPage } from './pages/SubscriptionsPage';
import { BudgetsPage } from './pages/BudgetsPage';
import { GoalsPage } from './pages/GoalsPage';
import { AgentActivityPage } from './pages/AgentActivityPage';
import { SettingsPage } from './pages/SettingsPage';

export default function App() {
  const [refreshTick, setRefreshTick] = useState(0);
  const bumpRefresh = () => setRefreshTick((t) => t + 1);

  return (
    <ToastProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout refreshTick={refreshTick} onDataChanged={bumpRefresh} />}>
            <Route path="/" element={<OverviewPage refreshTick={refreshTick} />} />
            <Route
              path="/transactions"
              element={<TransactionsPage refreshTick={refreshTick} onDataChanged={bumpRefresh} />}
            />
            <Route
              path="/investigator"
              element={<InvestigatorPage refreshTick={refreshTick} onDataChanged={bumpRefresh} />}
            />
            <Route path="/insights" element={<InsightsPage refreshTick={refreshTick} />} />
            <Route
              path="/subscriptions"
              element={<SubscriptionsPage refreshTick={refreshTick} onDataChanged={bumpRefresh} />}
            />
            <Route
              path="/budgets"
              element={<BudgetsPage refreshTick={refreshTick} onDataChanged={bumpRefresh} />}
            />
            <Route
              path="/goals"
              element={<GoalsPage refreshTick={refreshTick} onDataChanged={bumpRefresh} />}
            />
            <Route path="/agent-activity" element={<AgentActivityPage refreshTick={refreshTick} />} />
            <Route
              path="/settings"
              element={<SettingsPage refreshTick={refreshTick} onDataChanged={bumpRefresh} />}
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  );
}
