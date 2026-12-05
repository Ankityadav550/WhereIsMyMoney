import { API_BASE_URL } from '../services/api';

export function formatInr(value, decimals = 0) {
  const num = Number(value || 0);
  if (Number.isNaN(num)) return '₹0';
  const sign = num < 0 ? '-' : '';
  const abs = Math.abs(num);
  const formatted = abs.toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return `${sign}₹${formatted}`;
}

export function formatAxisInr(value) {
  const num = Number(value || 0);
  if (Number.isNaN(num) || num === 0) return '₹0';
  const sign = num < 0 ? '-' : '';
  const abs = Math.abs(num);
  if (abs >= 100000) return `${sign}₹${(abs / 100000).toFixed(1).replace(/\.0$/, '')}L`;
  if (abs >= 1000) return `${sign}₹${(abs / 1000).toFixed(1).replace(/\.0$/, '')}k`;
  return `${sign}₹${Math.round(abs)}`;
}

export function formatPct(value, decimals = 1) {
  const num = Number(value || 0);
  if (Number.isNaN(num)) return '0.0%';
  return `${num.toFixed(decimals)}%`;
}

export function extractApiError(error) {
  const payload = error?.response?.data;
  if (payload && typeof payload === 'object') {
    let message = error?.message || 'Request failed';
    if (typeof payload.detail === 'string' && payload.detail.trim()) {
      message = payload.detail;
    } else if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      message = payload.detail
        .map((item) => (typeof item === 'string' ? item : item?.msg || JSON.stringify(item)))
        .join('; ');
    } else if (payload.detail && typeof payload.detail === 'object') {
      message = payload.detail.message || JSON.stringify(payload.detail);
    }
    return { message, payload };
  }
  if (error?.code === 'ERR_NETWORK') {
    if (import.meta.env.DEV) {
      return {
        message: `Cannot reach FastAPI backend at ${
          API_BASE_URL || 'http://127.0.0.1:8000'
        }. Ensure uvicorn is running.`,
        payload: null,
      };
    }
    return {
      message: API_BASE_URL
        ? `Cannot reach backend server (${API_BASE_URL}). If the service is waking up, retry in a few seconds or verify CORS_ALLOWED_ORIGINS.`
        : 'Backend API URL is not configured. Set VITE_API_URL during the frontend build and redeploy.',
      payload: null,
    };
  }
  return {
    message: error?.message || 'Unexpected error occurred',
    payload: null,
  };
}
