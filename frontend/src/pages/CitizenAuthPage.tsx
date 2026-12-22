import { useState } from 'react';
import { ArrowLeft, Loader2 } from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { authApi } from '../api/auth';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { OtpVerifier } from '../components/common/OtpVerifier';

export function CitizenAuthPage() {
  const [params, setParams] = useSearchParams();
  const mode = params.get('mode') === 'register' ? 'register' : 'login';
  const { setSession } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [age, setAge] = useState('');
  const [isDisabled, setIsDisabled] = useState(false);
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [otpToken, setOtpToken] = useState('');
  const [verifiedPhone, setVerifiedPhone] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const switchMode = (next: 'login' | 'register') => {
    setError('');
    setParams({ mode: next });
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const auth = await authApi.loginCitizen(phone, password);
      setSession(auth);
      pushToast({ title: 'Welcome back!', message: `Signed in as ${auth.user.name}.`, variant: 'success' });
      navigate('/app');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!otpToken) {
      setError('Please verify your 10-digit mobile number via OTP first.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const auth = await authApi.registerCitizen({
        name: name.trim(),
        phone: verifiedPhone || phone,
        otpVerificationToken: otpToken,
        email: email.trim() || undefined,
        password,
        confirmPassword,
        age: age ? Number(age) : null,
        isDisabled,
      });
      setSession(auth);
      pushToast({ title: 'Account Created', message: 'Your citizen account is ready.', variant: 'success' });
      navigate('/app');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8">
      <div className="mx-auto max-w-md">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-civic-700 hover:underline">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to SlotSync Home
        </Link>

        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-xl font-extrabold text-civic-900">Citizen Portal</h1>
          <p className="mt-1 text-xs text-slate-500">Book tokens, track live queues, and manage appointments.</p>

          <div className="mt-4 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => switchMode('login')}
              className={`rounded-lg py-2 text-xs font-bold ${
                mode === 'login' ? 'bg-white text-civic-800 shadow-sm' : 'text-slate-600'
              }`}
            >
              Login
            </button>
            <button
              type="button"
              onClick={() => switchMode('register')}
              className={`rounded-lg py-2 text-xs font-bold ${
                mode === 'register' ? 'bg-white text-civic-800 shadow-sm' : 'text-slate-600'
              }`}
            >
              Register
            </button>
          </div>

          {mode === 'login' ? (
            <form onSubmit={handleLogin} className="mt-5 space-y-4">
              <div>
                <label htmlFor="cit-login-phone" className="mb-1 block text-xs font-semibold text-slate-700">
                  10-Digit Mobile Number
                </label>
                <input
                  id="cit-login-phone"
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="9876543210"
                  autoComplete="tel"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>
              <div>
                <label htmlFor="cit-login-pw" className="mb-1 block text-xs font-semibold text-slate-700">
                  Password
                </label>
                <input
                  id="cit-login-pw"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>
              {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">{error}</p>}
              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-civic-700 py-2.5 text-sm font-bold text-white hover:bg-civic-600 disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                Sign In
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="mt-5 space-y-3.5">
              <div>
                <label htmlFor="cit-name" className="mb-1 block text-xs font-semibold text-slate-700">
                  Full Name
                </label>
                <input
                  id="cit-name"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ravi Kumar"
                  autoComplete="name"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>
              <div>
                <label htmlFor="cit-phone" className="mb-1 block text-xs font-semibold text-slate-700">
                  10-Digit Mobile Number
                </label>
                <input
                  id="cit-phone"
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => {
                    setPhone(e.target.value);
                    setOtpToken('');
                  }}
                  placeholder="9876543210"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>

              <OtpVerifier
                phone={phone}
                purpose="citizen_register"
                onVerified={(tok, normPhone) => {
                  setOtpToken(tok);
                  setVerifiedPhone(normPhone);
                }}
              />

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="cit-email" className="mb-1 block text-xs font-semibold text-slate-700">
                    Email (Optional)
                  </label>
                  <input
                    id="cit-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.in"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                  />
                </div>
                <div>
                  <label htmlFor="cit-age" className="mb-1 block text-xs font-semibold text-slate-700">
                    Age (Optional)
                  </label>
                  <input
                    id="cit-age"
                    type="number"
                    min={1}
                    max={120}
                    value={age}
                    onChange={(e) => setAge(e.target.value)}
                    placeholder="28"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                  />
                </div>
              </div>

              <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={isDisabled}
                  onChange={(e) => setIsDisabled(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-civic-700"
                />
                I am differently abled (Tier 1 concurrency priority)
              </label>

              <div>
                <label htmlFor="cit-pw" className="mb-1 block text-xs font-semibold text-slate-700">
                  Password (min 8 chars, upper, lower, number)
                </label>
                <input
                  id="cit-pw"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>
              <div>
                <label htmlFor="cit-cpw" className="mb-1 block text-xs font-semibold text-slate-700">
                  Confirm Password
                </label>
                <input
                  id="cit-cpw"
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>
              {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">{error}</p>}
              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-civic-700 py-2.5 text-sm font-bold text-white hover:bg-civic-600 disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                Create Citizen Account
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
