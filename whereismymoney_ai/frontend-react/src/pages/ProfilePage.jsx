import React, { useState } from 'react';
import { Eye, EyeOff, KeyRound, LogOut, ShieldCheck, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { extractApiError } from '../utils/format';
import {
  getPasswordChecks,
  PasswordStrengthChecklist,
} from '../components/PasswordStrengthChecklist';

export function ProfilePage() {
  const { user, changePassword, logout } = useAuth();
  const { showToast } = useToast();

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [saving, setSaving] = useState(false);

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      showToast('error', 'Validation error', 'New passwords do not match.');
      return;
    }
    if (getPasswordChecks(newPassword).some((c) => !c.ok)) {
      showToast('error', 'Validation error', 'Please satisfy all password strength requirements.');
      return;
    }
    setSaving(true);
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      showToast('success', 'Password changed', 'All older refresh sessions were invalidated.');
    } catch (err) {
      showToast('error', 'Password update failed', extractApiError(err).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <div className="fintech-card space-y-5 p-6">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-blue-500/30 bg-blue-500/10 text-blue-400">
            <User className="h-6 w-6" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-white">{user?.full_name}</h2>
            <p className="text-xs text-slate-400">{user?.email}</p>
          </div>
        </div>

        <div className="space-y-3 rounded-xl border border-border bg-surface p-4 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Account ID</span>
            <span className="font-mono text-slate-200">#{user?.id}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Account Type</span>
            <span className="text-slate-200">
              {user?.is_demo ? 'Designated Demo / Legacy Account' : 'Standard User'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Data Isolation</span>
            <span className="inline-flex items-center gap-1 text-emerald-400">
              <ShieldCheck className="h-3.5 w-3.5" /> Strict per-user scoping
            </span>
          </div>
        </div>

        <button type="button" onClick={logout} className="btn-secondary w-full text-rose-300">
          <LogOut className="h-4 w-4" /> Sign Out
        </button>
      </div>

      <form onSubmit={handlePasswordChange} className="fintech-card space-y-4 p-6">
        <div className="flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-blue-400" />
          <div>
            <h2 className="text-base font-semibold text-white">Change Password</h2>
            <p className="text-xs text-slate-400">
              Updating your password revokes other active sessions
            </p>
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs text-slate-300">Current password</label>
          <input
            type={showPw ? 'text' : 'password'}
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            className="fintech-input"
            required
          />
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-300">New password</label>
          <div className="relative">
            <input
              type={showPw ? 'text' : 'password'}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Min 8 chars, upper, lower, number, symbol"
              className="fintech-input pr-10"
              required
            />
            <button
              type="button"
              onClick={() => setShowPw((s) => !s)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
              aria-label={showPw ? 'Hide passwords' : 'Show passwords'}
            >
              {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          <PasswordStrengthChecklist password={newPassword} />
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-300">Confirm new password</label>
          <input
            type={showPw ? 'text' : 'password'}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className="fintech-input"
            required
          />
        </div>

        <button type="submit" disabled={saving} className="btn-primary w-full">
          {saving ? 'Updating...' : 'Update Password'}
        </button>
      </form>
    </div>
  );
}
