import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Check, Loader2, UserPlus, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { extractApiError } from '../utils/format';
import { AuthShell } from '../components/AuthShell';

export function RegisterPage() {
  const { register } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const checks = useMemo(
    () => [
      { ok: password.length >= 8, label: 'At least 8 characters' },
      { ok: /[A-Z]/.test(password), label: 'One uppercase letter' },
      { ok: /[a-z]/.test(password), label: 'One lowercase letter' },
      { ok: /\d/.test(password), label: 'One number' },
      { ok: /[^A-Za-z0-9]/.test(password), label: 'One special character' },
    ],
    [password]
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (checks.some((c) => !c.ok)) {
      setError('Please satisfy all password strength requirements.');
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        confirm_password: confirmPassword,
      });
      showToast('success', 'Account created', 'Your isolated financial workspace is ready.');
      navigate('/', { replace: true });
    } catch (err) {
      const msg = extractApiError(err).message;
      setError(msg);
      showToast('error', 'Registration failed', msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Create your account"
      subtitle="Each account gets a completely isolated financial workspace."
      footer={
        <p className="text-slate-400">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-blue-400 hover:text-blue-300">
            Sign in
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
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Full name</label>
          <input
            type="text"
            autoComplete="name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Aarav Sharma"
            className="fintech-input"
            required
          />
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Email address</label>
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="fintech-input"
            required
          />
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Password</label>
          <input
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Create a strong password"
            className="fintech-input"
            required
          />
          <div className="mt-2 grid grid-cols-2 gap-1.5 rounded-xl border border-border bg-surface/80 p-2.5 text-[11px]">
            {checks.map((c) => (
              <div
                key={c.label}
                className={`flex items-center gap-1.5 ${
                  c.ok ? 'text-emerald-400' : 'text-slate-500'
                }`}
              >
                {c.ok ? <Check className="h-3 w-3 shrink-0" /> : <X className="h-3 w-3 shrink-0" />}
                <span>{c.label}</span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">
            Confirm password
          </label>
          <input
            type="password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="Repeat your password"
            className="fintech-input"
            required
          />
        </div>

        <button type="submit" disabled={submitting} className="btn-primary w-full">
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Creating account...
            </>
          ) : (
            <>
              <UserPlus className="h-4 w-4" /> Create Account
            </>
          )}
        </button>
      </form>
    </AuthShell>
  );
}
