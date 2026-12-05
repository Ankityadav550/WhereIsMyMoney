import React, { useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ErrorBoundary } from './components/ErrorBoundary';
import { ProtectedRoute, PublicOnlyRoute } from './components/ProtectedRoute';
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
import { ProfilePage } from './pages/ProfilePage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';

function AppRoutes() {
  const { user } = useAuth();
  const [refreshTick, setRefreshTick] = useState(0);
  const bumpRefresh = () => setRefreshTick((t) => t + 1);

  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route
          element={
            <Layout
              key={user?.id || 'auth'}
              refreshTick={refreshTick}
              onDataChanged={bumpRefresh}
            />
          }
        >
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
          <Route path="/profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <BrowserRouter>
          <AuthProvider>
            <AppRoutes />
          </AuthProvider>
        </BrowserRouter>
      </ToastProvider>
    </ErrorBoundary>
  );
}
