import { useState } from 'react';
import { Loader2, LogOut, Save } from 'lucide-react';
import { authApi } from '../api/auth';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { TopBar } from '../components/layout/TopBar';
import { OtpVerifier } from '../components/common/OtpVerifier';
import { priorityBadge } from '../components/ui/Badge';
import type { UserProfile } from '../types';

export function UserInfoPage() {
  const { user, refreshProfile, logout } = useAuth();
  const { pushToast } = useToast();
  const profile = user as UserProfile;

  const [name, setName] = useState(profile?.name || '');
  const [phone, setPhone] = useState(profile?.phone || '');
  const [phoneOtpToken, setPhoneOtpToken] = useState('');
  const [email, setEmail] = useState(profile?.email || '');
  const [age, setAge] = useState(profile?.age ? String(profile.age) : '');
  const [isDisabled, setIsDisabled] = useState(Boolean(profile?.isDisabled));
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const phoneChanged = phone.replace(/\D/g, '').slice(-10) !== (profile?.phone || '').replace(/\D/g, '').slice(-10);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (phoneChanged && !phoneOtpToken) {
      setError('Please verify your new mobile number with OTP before saving.');
      return;
    }
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        name: name.trim(),
        email: email.trim() || undefined,
        age: age ? Number(age) : undefined,
        isDisabled,
      };
      if (phoneChanged) {
        payload.phone = phone.trim();
        payload.otpVerificationToken = phoneOtpToken;
      }
      if (newPassword) {
        payload.currentPassword = currentPassword;
        payload.newPassword = newPassword;
        payload.confirmNewPassword = confirmNewPassword;
      }
      await authApi.updateMyProfile(payload);
      await refreshProfile();
      setCurrentPassword('');
      setNewPassword('');
      setConfirmNewPassword('');
      setPhoneOtpToken('');
      pushToast({ title: 'Profile Updated', message: 'Your UserInfo changes were saved.', variant: 'success' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save changes.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar title="User Profile" />
      <main className="mx-auto max-w-2xl px-4 py-6 sm:px-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h1 className="text-xl font-extrabold text-civic-900">UserInfo</h1>
              <p className="text-xs text-slate-500">These details auto-fill your booking forms.</p>
            </div>
            {profile?.priorityTier && priorityBadge(profile.priorityTier)}
          </div>

          <form onSubmit={handleSave} className="mt-5 space-y-4">
            <div>
              <label htmlFor="u-name" className="mb-1 block text-xs font-semibold text-slate-700">
                Full Name
              </label>
              <input
                id="u-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="u-phone" className="mb-1 block text-xs font-semibold text-slate-700">
                  Mobile Number
                </label>
                <input
                  id="u-phone"
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => {
                    setPhone(e.target.value);
                    setPhoneOtpToken('');
                  }}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="u-email" className="mb-1 block text-xs font-semibold text-slate-700">
                  Email Address
                </label>
                <input
                  id="u-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                />
              </div>
            </div>

            {phoneChanged && (
              <OtpVerifier
                phone={phone}
                purpose="phone_change"
                onVerified={(tok) => setPhoneOtpToken(tok)}
              />
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="u-age" className="mb-1 block text-xs font-semibold text-slate-700">
                  Age
                </label>
                <input
                  id="u-age"
                  type="number"
                  min={1}
                  max={120}
                  value={age}
                  onChange={(e) => setAge(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                />
              </div>
              <div className="flex items-end pb-2">
                <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                  <input
                    type="checkbox"
                    checked={isDisabled}
                    onChange={(e) => setIsDisabled(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-civic-700"
                  />
                  Disability Status (Tier 1 Priority)
                </label>
              </div>
            </div>

            <div className="space-y-3 border-t border-slate-100 pt-4">
              <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Change Password (Optional)</p>
              <input
                type="password"
                placeholder="Current Password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
              />
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <input
                  type="password"
                  placeholder="New Password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                />
                <input
                  type="password"
                  placeholder="Confirm New Password"
                  value={confirmNewPassword}
                  onChange={(e) => setConfirmNewPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                />
              </div>
            </div>

            {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">{error}</p>}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-xl bg-civic-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-civic-600 disabled:opacity-60"
              >
                {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Save className="h-4 w-4" aria-hidden="true" />}
                Save Changes
              </button>
              <button
                type="button"
                onClick={logout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm font-bold text-red-700 hover:bg-red-100"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Logout
              </button>
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}
