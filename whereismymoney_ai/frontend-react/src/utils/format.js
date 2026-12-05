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

export function formatPct(value, decimals = 1) {
  const num = Number(value || 0);
  if (Number.isNaN(num)) return '0.0%';
  return `${num.toFixed(decimals)}%`;
}

export function extractApiError(error) {
  const payload = error?.response?.data;
  if (payload && typeof payload === 'object') {
    return {
      message: payload.detail || error.message || 'Request failed',
      payload,
    };
  }
  if (error?.code === 'ERR_NETWORK') {
    return {
      message:
        'Cannot reach FastAPI backend. Ensure uvicorn is running on http://127.0.0.1:8000.',
      payload: null,
    };
  }
  return {
    message: error?.message || 'Unexpected error occurred',
    payload: null,
  };
}
