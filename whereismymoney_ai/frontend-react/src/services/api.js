import axios from 'axios';

export const API_BASE_URL =
  (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

// System & Health
export const getHealth = async () => (await apiClient.get('/health')).data;

// Transactions & Statement Import
export const getTransactions = async () => (await apiClient.get('/transactions')).data;

export const inspectStatement = async (file, sheetName = null) => {
  const form = new FormData();
  form.append('file', file);
  if (sheetName) form.append('sheet_name', sheetName);
  return (await apiClient.post('/transactions/inspect', form)).data;
};

export const uploadStatement = async (
  file,
  { mapping = null, sheetName = null, mode = null } = {}
) => {
  const form = new FormData();
  form.append('file', file);
  if (mapping) form.append('mapping', JSON.stringify(mapping));
  if (sheetName) form.append('sheet_name', sheetName);
  if (mode) form.append('mode', mode);
  return (await apiClient.post('/transactions/upload', form)).data;
};

export const updateTransactionCategory = async (txId, category) =>
  (await apiClient.patch(`/transactions/${txId}/category`, { category })).data;

export const getImportHistory = async () =>
  (await apiClient.get('/transactions/imports')).data;

// Financial Intelligence & Analytics
export const getAnalysis = async () => (await apiClient.get('/analysis')).data;

export const getOverview = async ({ period = 'all', startDate = null, endDate = null } = {}) => {
  const params = { period };
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;
  return (await apiClient.get('/analytics/overview', { params })).data;
};

export const getSpendingIntelligence = async ({
  period = 'all',
  startDate = null,
  endDate = null,
} = {}) => {
  const params = { period };
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;
  return (await apiClient.get('/analytics/spending', { params })).data;
};

export const getRecurringPayments = async () =>
  (await apiClient.get('/analytics/recurring')).data;

export const getDuplicateCandidates = async () =>
  (await apiClient.get('/analytics/duplicates')).data;

export const getUnusualTransactions = async () =>
  (await apiClient.get('/analytics/anomalies')).data;

export const getSavingsOpportunities = async (savingsGoal = 3000) =>
  (await apiClient.get('/analytics/savings', { params: { savings_goal: savingsGoal } })).data;

// LangGraph AI Investigator & Activity
export const runInvestigation = async ({
  goal,
  monthly_savings_goal = 3000,
  auto_execute = false,
}) =>
  (
    await apiClient.post(
      '/agent/investigate',
      { goal, monthly_savings_goal, auto_execute },
      { timeout: 120000 }
    )
  ).data;

export const getAgentRuns = async (limit = 50) =>
  (await apiClient.get('/agent/runs', { params: { limit } })).data;

export const getAgentRun = async (runId) =>
  (await apiClient.get(`/agent/runs/${runId}`)).data;

export const approveAgentRun = async (runId, { decisions = [], approve_all = false }) =>
  (await apiClient.post(`/agent/runs/${runId}/approve`, { decisions, approve_all })).data;

// Budgets, Reminders, Goals, Actions & Settings
export const getBudgets = async () => (await apiClient.get('/budgets')).data;
export const createBudget = async (category, monthly_limit) =>
  (await apiClient.post('/budgets', { category, monthly_limit })).data;
export const deleteBudget = async (budgetId) =>
  (await apiClient.delete(`/budgets/${budgetId}`)).data;

export const getReminders = async () => (await apiClient.get('/reminders')).data;
export const createReminder = async (title, due_date, note = '') =>
  (await apiClient.post('/reminders', { title, due_date, note })).data;
export const updateReminderStatus = async (reminderId, status) =>
  (await apiClient.patch(`/reminders/${reminderId}`, { status })).data;
export const deleteReminder = async (reminderId) =>
  (await apiClient.delete(`/reminders/${reminderId}`)).data;

export const getGoals = async () => (await apiClient.get('/goals')).data;
export const createGoal = async (payload) => (await apiClient.post('/goals', payload)).data;
export const updateGoal = async (goalId, payload) =>
  (await apiClient.patch(`/goals/${goalId}`, payload)).data;
export const deleteGoal = async (goalId) => (await apiClient.delete(`/goals/${goalId}`)).data;

export const getActions = async () => (await apiClient.get('/actions')).data;

export const getSettings = async () => (await apiClient.get('/settings')).data;
export const updateSettings = async (payload) =>
  (await apiClient.put('/settings', payload)).data;
