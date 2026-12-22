import { useEffect, useState } from 'react';
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  CalendarClock,
  RefreshCw,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { authApi } from '../api/auth';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { DemoAccount } from '../types';

export function LandingPage() {
  const { setSession, token, role } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [demoAccounts, setDemoAccounts] = useState<DemoAccount[]>([]);
  const [loadingDemo, setLoadingDemo] = useState<string | null>(null);

  useEffect(() => {
    if (token && role) {
      navigate(role === 'officer' ? '/officer' : role === 'admin' ? '/admin' : '/app', { replace: true });
    }
  }, [token, role, navigate]);

  useEffect(() => {
    if (import.meta.env.VITE_DEMO_MODE === 'false') return;
    authApi
      .getDemoAccounts()
      .then((res) => setDemoAccounts(res.accounts))
      .catch(() => setDemoAccounts([]));
  }, []);

  const handleDemoLogin = async (acct: DemoAccount) => {
    setLoadingDemo(acct.identifier);
    try {
      const auth =
        acct.role === 'citizen'
          ? await authApi.loginCitizen(acct.identifier, acct.password)
          : acct.role === 'officer'
          ? await authApi.loginOfficer(acct.identifier, acct.password)
          : await authApi.loginAdmin(acct.identifier, acct.password);
      setSession(auth);
      pushToast({ title: `Signed in as ${acct.label}`, message: acct.hint, variant: 'success' });
      navigate(acct.role === 'officer' ? '/officer' : acct.role === 'admin' ? '/admin' : '/app');
    } catch (err) {
      pushToast({
        title: 'Demo Login Failed',
        message:
          err instanceof Error
            ? err.message
            : 'Ensure backend is running and seed.py has populated demo accounts.',
        variant: 'error',
      });
    } finally {
      setLoadingDemo(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="h-1 bg-gradient-to-r from-saffron-500 via-white to-emerald-600" aria-hidden="true" />

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-civic-700 text-sm font-extrabold text-white">
              SS
            </span>
            <div>
              <p className="text-base font-extrabold tracking-tight text-civic-800">SlotSync</p>
              <p className="text-[11px] font-medium text-slate-500">India Civic Queue Intelligence</p>
            </div>
          </div>
          <nav className="flex items-center gap-2">
            <Link
              to="/citizen/auth?mode=login"
              className="rounded-xl px-3.5 py-2 text-xs font-semibold text-civic-700 hover:bg-civic-50 sm:text-sm"
            >
              Citizen Login
            </Link>
            <Link
              to="/officer/auth?mode=login"
              className="rounded-xl bg-civic-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-civic-600 sm:text-sm"
            >
              Officer Portal
            </Link>
          </nav>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-16">
          <div className="lg:col-span-7">
            <p className="inline-flex items-center gap-1.5 rounded-full border border-civic-200 bg-civic-50 px-3 py-1 text-xs font-bold text-civic-700">
              <BrainCircuit className="h-3.5 w-3.5" aria-hidden="true" />
              ML-Driven Queue Prediction &amp; Adaptive Scheduling
            </p>
            <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-civic-900 sm:text-5xl sm:leading-[1.1]">
              Zero-chaos visits to Indian government offices.
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600">
              SlotSync serves RTO, Banking, Revenue, Post Office, Municipal, and Electrical departments with real-time
              Gradient Boosting wait predictions, fair non-degrading priority queues, pooled service counters, and
              instant 1-tap rescheduling whenever an officer is unavailable.
            </p>

            <div className="mt-7 flex flex-wrap gap-3">
              <Link
                to="/citizen/auth?mode=register"
                className="inline-flex items-center gap-2 rounded-xl bg-civic-700 px-5 py-3 text-sm font-bold text-white shadow-sm hover:bg-civic-600"
              >
                Register as Citizen
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/citizen/auth?mode=login"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-bold text-slate-800 hover:bg-slate-50"
              >
                Citizen Login
              </Link>
              <Link
                to="/officer/auth?mode=register"
                className="inline-flex items-center gap-2 rounded-xl border border-civic-200 bg-civic-50 px-5 py-3 text-sm font-bold text-civic-700 hover:bg-civic-100"
              >
                Officer Register / Login
              </Link>
            </div>
          </div>

          {/* Demo Login Switcher */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-lg">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold text-civic-900">Quick Demo Login Switcher</h2>
                <span className="rounded-full bg-saffron-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-saffron-600">
                  Prototype
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Sign in instantly using seeded test accounts (all passwords: <code className="font-semibold">Password@123</code>).
              </p>

              {demoAccounts.length > 0 ? (
                <div className="mt-4 grid grid-cols-1 gap-2">
                  {demoAccounts.map((acct) => (
                    <button
                      key={acct.identifier}
                      type="button"
                      disabled={loadingDemo !== null}
                      onClick={() => handleDemoLogin(acct)}
                      className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2.5 text-left transition-colors hover:border-civic-500 hover:bg-civic-50 disabled:opacity-50"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-xs font-bold text-slate-900">{acct.label}</p>
                        <p className="truncate text-[11px] text-slate-500">{acct.hint}</p>
                      </div>
                      <span className="ml-3 shrink-0 rounded-lg bg-white px-2.5 py-1 text-[11px] font-bold text-civic-700 ring-1 ring-slate-200">
                        {loadingDemo === acct.identifier ? 'Signing in...' : 'Enter'}
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <p className="mt-4 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                  Start the FastAPI backend with seeded data to enable one-click demo logins, or use the manual Login
                  buttons.
                </p>
              )}
            </div>
          </div>
        </section>

        {/* Value pillars */}
        <section className="border-t border-slate-200 bg-white py-12">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  icon: Activity,
                  title: 'ML Wait-Time Engine',
                  desc: 'Scikit-learn Gradient Boosting predicts live ETAs from queue length, active officers, service complexity, and hour.',
                },
                {
                  icon: ShieldCheck,
                  title: 'Non-Degrading Priority',
                  desc: 'Differently Abled & Senior 60+ win simultaneous tie-breaks without ever pushing earlier confirmed citizens back.',
                },
                {
                  icon: Users,
                  title: 'Pooled Service Counters',
                  desc: 'Bookings attach to a service pool, not one clerk — any available officer calls the next waiting token atomically.',
                },
                {
                  icon: RefreshCw,
                  title: 'Adaptive Rescheduling',
                  desc: 'If an officer marks absent and capacity drops, overflow tokens receive instant 1-tap optimal alternative slots.',
                },
              ].map((feat) => {
                const Icon = feat.icon;
                return (
                  <div key={feat.title} className="rounded-2xl border border-slate-200 bg-slate-50/60 p-5">
                    <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-civic-700 text-white">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <h3 className="mt-3 text-sm font-bold text-slate-900">{feat.title}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{feat.desc}</p>
                  </div>
                );
              })}
            </div>
            <div className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-civic-800 px-6 py-5 text-white">
              <div className="flex items-center gap-3">
                <CalendarClock className="h-6 w-6 text-saffron-500" aria-hidden="true" />
                <div>
                  <p className="text-sm font-bold">4-Day Rolling Booking Window · 6 Government Departments</p>
                  <p className="text-xs text-civic-200">
                    RTO · Banking · Revenue · Post Office · Municipal · Electrical (12:30–01:30 PM Lunch protected)
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <UserCheck className="h-4 w-4 text-emerald-400" aria-hidden="true" />
                <span className="text-xs font-semibold text-emerald-200">JWT + OTP + RBAC Protected</span>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
