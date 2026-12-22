import { useEffect, useState } from 'react';
import { ArrowLeft, CheckCircle2, Loader2 } from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { authApi } from '../api/auth';
import { citizenApi } from '../api/citizen';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { OtpVerifier } from '../components/common/OtpVerifier';
import type { DepartmentItem, LocationItem, ServiceItem } from '../types';

export function OfficerAuthPage() {
  const [params, setParams] = useSearchParams();
  const mode = params.get('mode') === 'register' ? 'register' : 'login';
  const { setSession } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const [employeeId, setEmployeeId] = useState('');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [otpToken, setOtpToken] = useState('');
  const [verifiedPhone, setVerifiedPhone] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [locationId, setLocationId] = useState('');
  const [selectedServiceIds, setSelectedServiceIds] = useState<string[]>([]);
  const [counterNumber, setCounterNumber] = useState('1');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [locations, setLocations] = useState<LocationItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [pendingNotice, setPendingNotice] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (mode !== 'register') return;
    Promise.all([citizenApi.getLocations(), citizenApi.getDepartments()])
      .then(([locs, depts]) => {
        setLocations(locs);
        setDepartments(depts);
        if (locs.length && !locationId) setLocationId(locs[0].id);
        if (depts.length && !departmentId) setDepartmentId(depts[0].id);
      })
      .catch(() => {});
  }, [mode, locationId, departmentId]);

  useEffect(() => {
    if (!departmentId || !locationId) return;
    citizenApi
      .getDepartmentServices(departmentId, locationId)
      .then((list) => {
        setServices(list);
        setSelectedServiceIds([]);
      })
      .catch(() => setServices([]));
  }, [departmentId, locationId]);

  const toggleService = (sid: string) => {
    setSelectedServiceIds((prev) => (prev.includes(sid) ? prev.filter((id) => id !== sid) : [...prev, sid]));
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const auth = await authApi.loginOfficer(employeeId.trim(), password);
      setSession(auth);
      pushToast({ title: 'Officer Signed In', message: `Welcome, ${auth.user.name}.`, variant: 'success' });
      navigate('/officer');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Officer login failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!otpToken) {
      setError('Please verify your phone number via OTP first.');
      return;
    }
    if (selectedServiceIds.length === 0) {
      setError('Select at least one service handled by your counter.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await authApi.registerOfficer({
        employeeId: employeeId.trim().toUpperCase(),
        name: name.trim(),
        phone: verifiedPhone || phone,
        otpVerificationToken: otpToken,
        departmentId,
        serviceIds: selectedServiceIds,
        locationId,
        counterNumber: Number(counterNumber) || 1,
        password,
        confirmPassword,
      });
      setPendingNotice(res.message);
      pushToast({
        title: 'Officer Registration Submitted',
        message: 'Admin approval is required before signing in.',
        variant: 'success',
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8">
      <div className="mx-auto max-w-lg">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-civic-700 hover:underline">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to SlotSync Home
        </Link>

        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-xl font-extrabold text-civic-900">Officer Portal</h1>
          <p className="mt-1 text-xs text-slate-500">
            Manage daily counter attendance, call pooled tokens, and handle no-shows.
          </p>

          <div className="mt-4 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => {
                setError('');
                setPendingNotice('');
                setParams({ mode: 'login' });
              }}
              className={`rounded-lg py-2 text-xs font-bold ${
                mode === 'login' ? 'bg-white text-civic-800 shadow-sm' : 'text-slate-600'
              }`}
            >
              Officer Login
            </button>
            <button
              type="button"
              onClick={() => {
                setError('');
                setPendingNotice('');
                setParams({ mode: 'register' });
              }}
              className={`rounded-lg py-2 text-xs font-bold ${
                mode === 'register' ? 'bg-white text-civic-800 shadow-sm' : 'text-slate-600'
              }`}
            >
              Officer Register
            </button>
          </div>

          {pendingNotice ? (
            <div className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
              <p className="flex items-center gap-2 font-bold">
                <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                Pending Admin Approval
              </p>
              <p className="mt-1 text-xs leading-relaxed">{pendingNotice}</p>
              <button
                type="button"
                onClick={() => {
                  setPendingNotice('');
                  setParams({ mode: 'login' });
                }}
                className="mt-3 rounded-lg bg-emerald-700 px-3.5 py-2 text-xs font-bold text-white"
              >
                Go to Login
              </button>
            </div>
          ) : mode === 'login' ? (
            <form onSubmit={handleLogin} className="mt-5 space-y-4">
              <div>
                <label htmlFor="off-emp" className="mb-1 block text-xs font-semibold text-slate-700">
                  Employee ID
                </label>
                <input
                  id="off-emp"
                  type="text"
                  required
                  value={employeeId}
                  onChange={(e) => setEmployeeId(e.target.value)}
                  placeholder="EMP_RTO_101"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm uppercase focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>
              <div>
                <label htmlFor="off-pw" className="mb-1 block text-xs font-semibold text-slate-700">
                  Password
                </label>
                <input
                  id="off-pw"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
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
                Sign In to Counter
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="mt-5 space-y-3.5">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="off-reg-emp" className="mb-1 block text-xs font-semibold text-slate-700">
                    Unique Employee ID
                  </label>
                  <input
                    id="off-reg-emp"
                    type="text"
                    required
                    value={employeeId}
                    onChange={(e) => setEmployeeId(e.target.value)}
                    placeholder="EMP_RTO_205"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm uppercase focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                  />
                </div>
                <div>
                  <label htmlFor="off-reg-name" className="mb-1 block text-xs font-semibold text-slate-700">
                    Full Name
                  </label>
                  <input
                    id="off-reg-name"
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="K. Venkateswara Rao"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="off-reg-phone" className="mb-1 block text-xs font-semibold text-slate-700">
                  Mobile Number
                </label>
                <input
                  id="off-reg-phone"
                  type="tel"
                  required
                  value={phone}
                  onChange={(e) => {
                    setPhone(e.target.value);
                    setOtpToken('');
                  }}
                  placeholder="9100000333"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                />
              </div>

              <OtpVerifier
                phone={phone}
                purpose="officer_register"
                onVerified={(tok, normPhone) => {
                  setOtpToken(tok);
                  setVerifiedPhone(normPhone);
                }}
              />

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label htmlFor="off-loc" className="mb-1 block text-xs font-semibold text-slate-700">
                    Location
                  </label>
                  <select
                    id="off-loc"
                    value={locationId}
                    onChange={(e) => setLocationId(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
                  >
                    {locations.map((loc) => (
                      <option key={loc.id} value={loc.id}>
                        {loc.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="off-dept" className="mb-1 block text-xs font-semibold text-slate-700">
                    Department
                  </label>
                  <select
                    id="off-dept"
                    value={departmentId}
                    onChange={(e) => setDepartmentId(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
                  >
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="off-ctr" className="mb-1 block text-xs font-semibold text-slate-700">
                    Counter #
                  </label>
                  <input
                    id="off-ctr"
                    type="number"
                    min={1}
                    max={50}
                    value={counterNumber}
                    onChange={(e) => setCounterNumber(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <p className="mb-1.5 text-xs font-semibold text-slate-700">
                  Services Handled (Multi-select) <span className="text-red-500">*</span>
                </p>
                <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                  {services.map((s) => (
                    <label
                      key={s.id}
                      className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium ${
                        selectedServiceIds.includes(s.id)
                          ? 'border-civic-600 bg-civic-50 text-civic-800'
                          : 'border-slate-200 bg-white text-slate-700'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={selectedServiceIds.includes(s.id)}
                        onChange={() => toggleService(s.id)}
                        className="h-3.5 w-3.5 rounded border-slate-300 text-civic-700"
                      />
                      <span>{s.serviceName}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="off-reg-pw" className="mb-1 block text-xs font-semibold text-slate-700">
                    Password
                  </label>
                  <input
                    id="off-reg-pw"
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="off-reg-cpw" className="mb-1 block text-xs font-semibold text-slate-700">
                    Confirm Password
                  </label>
                  <input
                    id="off-reg-cpw"
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">{error}</p>}
              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-civic-700 py-2.5 text-sm font-bold text-white hover:bg-civic-600 disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
                Submit for Admin Approval
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
