import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { KeyRound, Loader2, Info } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractApiError } from '../utils/format';
import { AuthShell } from '../components/AuthShell';

export function ForgotPasswordPage() {
  const { forgotPassword } = useAuth();
  const [email, setEmail] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [responseInfo, setResponseInfo] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setResponseInfo(null);
    setSubmitting(true);
    try {
      const res = await forgotPassword(email.trim());
      setResponseInfo(res);
    } catch (err) {
      setError(extractApiError(err).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Forgot your password?"
      subtitle="Generate a single-use password reset token."
      footer={
        <p className="text-slate-400">
          Remembered it?{' '}
          <Link to="/login" className="font-semibold text-blue-400 hover:text-blue-300">
            Back to sign in
          </Link>
        </p>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-3.5 py-2.5 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Email address</label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="fintech-input"
            required
          />
        </div>

        <button type="submit" disabled={submitting} className="btn-primary w-full">
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Requesting reset...
            </>
          ) : (
            <>
              <KeyRound className="h-4 w-4" /> Request Reset Token
            </>
          )}
        </button>
      </form>

      {responseInfo && (
        <div className="mt-5 space-y-3 rounded-xl border border-blue-500/30 bg-blue-950/30 p-4 text-xs text-slate-200">
          <div className="flex items-start gap-2">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-400" />
            <div>
              <p className="font-medium">{responseInfo.message}</p>
              <p className="mt-1 text-slate-400">{responseInfo.delivery_notice}</p>
            </div>
          </div>

          {responseInfo.dev_reset_token && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-950/40 p-3">
              <p className="font-semibold text-amber-300">
                Development-Only Reset Token (hidden in production)
              </p>
              <code className="mt-1 block break-all rounded bg-canvas px-2 py-1.5 font-mono text-[11px] text-amber-100">
                {responseInfo.dev_reset_token}
              </code>
              <Link
                to={`/reset-password?token=${encodeURIComponent(responseInfo.dev_reset_token)}`}
                className="btn-primary mt-3 w-full py-2 text-xs"
              >
                Continue to Reset Password
              </Link>
            </div>
          )}
        </div>
      )}
    </AuthShell>
  );
}
