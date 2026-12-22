import { useCallback, useEffect, useState } from 'react';
import {
  BrainCircuit,
  CheckCircle2,
  Loader2,
  LogOut,
  Plus,
  RefreshCw,
  ShieldAlert,
  Users,
  XCircle,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { adminApi } from '../api/admin';
import { citizenApi } from '../api/citizen';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import type {
  AdminAnalyticsResponse,
  AuditLogItem,
  DepartmentItem,
  LocationItem,
  OfficerProfile,
  ServiceItem,
} from '../types';

type Tab = 'overview' | 'officers' | 'services' | 'ml' | 'audit';

export function AdminDashboardPage() {
  const { logout } = useAuth();
  const { pushToast } = useToast();

  const [tab, setTab] = useState<Tab>('overview');
  const [analytics, setAnalytics] = useState<AdminAnalyticsResponse | null>(null);
  const [officers, setOfficers] = useState<OfficerProfile[]>([]);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [locations, setLocations] = useState<LocationItem[]>([]);
  const [retraining, setRetraining] = useState(false);
  const [busyOfficerId, setBusyOfficerId] = useState<string | null>(null);

  const [svcModalOpen, setSvcModalOpen] = useState(false);
  const [newSvc, setNewSvc] = useState({
    departmentId: '',
    locationId: '',
    serviceName: '',
    serviceCode: '',
    description: '',
    requiredDocs: 'Aadhaar Card, Supporting Form',
    avgProcessingMinutes: 8,
    slotCapacityPerOfficer: 15,
  });

  const loadAll = useCallback(async () => {
    try {
      const [an, offs, svcs, logs, depts, locs] = await Promise.all([
        adminApi.getAnalytics(),
        adminApi.getOfficers(),
        adminApi.getServices(),
        adminApi.getAuditLogs(100),
        citizenApi.getDepartments(),
        citizenApi.getLocations(),
      ]);
      setAnalytics(an);
      setOfficers(offs);
      setServices(svcs);
      setAuditLogs(logs);
      setDepartments(depts);
      setLocations(locs);
      if (!newSvc.departmentId && depts.length) {
        setNewSvc((p) => ({ ...p, departmentId: depts[0].id, locationId: locs[0]?.id || '' }));
      }
    } catch (err) {
      pushToast({
        title: 'Admin Fetch Failed',
        message: err instanceof Error ? err.message : 'Unable to load governance data.',
        variant: 'error',
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pushToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleOfficerApproval = async (officer: OfficerProfile, approve: boolean) => {
    setBusyOfficerId(officer.id);
    try {
      await adminApi.approveOfficer(officer.id, approve, officer.counterNumber ?? 1);
      await loadAll();
      pushToast({
        title: approve ? 'Officer Approved' : 'Officer Revoked',
        message: `${officer.name} (${officer.employeeId}) updated.`,
        variant: approve ? 'success' : 'warning',
      });
    } catch (err) {
      pushToast({
        title: 'Update Failed',
        message: err instanceof Error ? err.message : 'Unable to update officer.',
        variant: 'error',
      });
    } finally {
      setBusyOfficerId(null);
    }
  };

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      const meta = await adminApi.retrainMl();
      await loadAll();
      pushToast({
        title: 'ML Model Retrained',
        message: `R² = ${meta.r2}, MAE = ${meta.mae} min (${meta.historicalSamples} real logs included).`,
        variant: 'success',
      });
    } catch (err) {
      pushToast({
        title: 'Retrain Failed',
        message: err instanceof Error ? err.message : 'Model retrain error.',
        variant: 'error',
      });
    } finally {
      setRetraining(false);
    }
  };

  const handleCreateService = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adminApi.createService({
        departmentId: newSvc.departmentId,
        locationId: newSvc.locationId,
        serviceName: newSvc.serviceName,
        serviceCode: newSvc.serviceCode.toUpperCase(),
        description: newSvc.description,
        requiredDocs: newSvc.requiredDocs.split(',').map((d) => d.trim()).filter(Boolean),
        avgProcessingMinutes: Number(newSvc.avgProcessingMinutes),
        slotCapacityPerOfficer: Number(newSvc.slotCapacityPerOfficer),
      });
      setSvcModalOpen(false);
      await loadAll();
      pushToast({ title: 'Service Created', message: `${newSvc.serviceName} is now live.`, variant: 'success' });
    } catch (err) {
      pushToast({
        title: 'Creation Failed',
        message: err instanceof Error ? err.message : 'Check service code uniqueness.',
        variant: 'error',
      });
    }
  };

  const summary = analytics?.summary;
  const ml = analytics?.mlMetrics;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white">
        <div className="h-1 bg-gradient-to-r from-saffron-500 via-white to-emerald-600" aria-hidden="true" />
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-civic-600">Governance Console</p>
            <h1 className="text-lg font-extrabold text-civic-900">SlotSync Admin Dashboard</h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadAll}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
        {/* Tabs */}
        <div className="flex gap-2 overflow-x-auto pb-1">
          {(
            [
              ['overview', 'KPIs & Analytics'],
              ['officers', `Officers (${summary?.pendingOfficersCount ?? 0} pending)`],
              ['services', 'Services'],
              ['ml', 'ML Model Lab'],
              ['audit', 'Audit Logs'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`shrink-0 rounded-xl px-4 py-2 text-xs font-bold ${
                tab === key
                  ? 'bg-civic-700 text-white shadow-sm'
                  : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Overview KPIs + Charts */}
        {tab === 'overview' && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              {[
                { label: 'Total Bookings', value: summary?.totalBookings ?? 0, sub: `${summary?.activeBookings ?? 0} active now` },
                { label: 'Avg Predicted Wait', value: `${summary?.avgPredictedWaitMinutes ?? 0}m`, sub: `Actual: ${summary?.avgActualWaitMinutes ?? 0}m` },
                { label: 'Active Officers', value: summary?.activeOfficersCount ?? 0, sub: `${summary?.pendingOfficersCount ?? 0} awaiting approval` },
                { label: 'Reschedule Alerts', value: summary?.rescheduleRequiredBookings ?? 0, sub: `${summary?.completedBookings ?? 0} completed` },
              ].map((kpi) => (
                <div key={kpi.label} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <p className="text-xs font-semibold text-slate-500">{kpi.label}</p>
                  <p className="mt-1 text-3xl font-extrabold text-civic-900 tabular-nums">{kpi.value}</p>
                  <p className="mt-1 text-[11px] font-medium text-slate-500">{kpi.sub}</p>
                </div>
              ))}
            </div>

            <div className="grid gap-5 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-4 text-sm font-extrabold text-slate-900">Bookings &amp; Active Officers by Department</h2>
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics?.byDepartment || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="departmentCode" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="totalBookings" name="Total Bookings" fill="#0f2942" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="activeOfficers" name="Active Officers" fill="#059669" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-4 text-sm font-extrabold text-slate-900">Predicted vs Actual Avg Wait (min)</h2>
                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics?.byDepartment || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="departmentCode" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="avgPredictedWaitMinutes" name="ML Predicted" fill="#1d4f7a" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="avgActualWaitMinutes" name="Actual Wait" fill="#d97706" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Officer Approval & Revocation */}
        {tab === 'officers' && (
          <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-100 px-5 py-3.5">
              <h2 id="admin-officers-caption" className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
                <Users className="h-4 w-4 text-civic-600" aria-hidden="true" />
                Officer Roster &amp; Approvals
              </h2>
            </div>
            <div tabIndex={0} role="region" aria-labelledby="admin-officers-caption" className="ss-table-wrapper">
              <table className="ss-table ss-table-stack text-left text-xs">
                <thead className="bg-slate-50 uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Officer</th>
                    <th className="px-4 py-3">Dept / Location</th>
                    <th className="px-4 py-3">Services</th>
                    <th className="px-4 py-3">Attendance</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {officers.map((off) => (
                    <tr key={off.id}>
                      <th scope="row" className="px-4 py-3 font-bold text-slate-900">
                        {off.name}
                        <p className="text-[11px] font-normal text-slate-500">{off.employeeId}</p>
                      </th>
                      <td data-label="Dept / Location" className="px-4 py-3">
                        {off.departmentName} · {off.locationName} (Ctr {off.counterNumber ?? '-'})
                      </td>
                      <td data-label="Services" className="px-4 py-3 max-w-xs truncate">
                        {(off.serviceNames || []).join(', ')}
                      </td>
                      <td data-label="Attendance" className="px-4 py-3 capitalize">
                        {off.dailyAttendance?.status?.replace('_', ' ') || 'Not checked in'}
                      </td>
                      <td data-label="Status" className="px-4 py-3">
                        {off.isApproved ? <Badge tone="emerald">Approved</Badge> : <Badge tone="amber">Pending</Badge>}
                      </td>
                      <td data-label="Action" className="px-4 py-3 text-right">
                        {off.isApproved ? (
                          <button
                            type="button"
                            disabled={busyOfficerId === off.id}
                            onClick={() => handleOfficerApproval(off, false)}
                            className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 font-bold text-red-700 hover:bg-red-100"
                          >
                            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                            Revoke
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={busyOfficerId === off.id}
                            onClick={() => handleOfficerApproval(off, true)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-bold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Approve
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* Services Management */}
        {tab === 'services' && (
          <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
              <h2 id="admin-services-caption" className="text-sm font-extrabold text-slate-900">
                Pooled Government Services ({services.length})
              </h2>
              <button
                type="button"
                onClick={() => setSvcModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-civic-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-civic-600"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add Service
              </button>
            </div>
            <div tabIndex={0} role="region" aria-labelledby="admin-services-caption" className="ss-table-wrapper">
              <table className="ss-table ss-table-stack text-left text-xs">
                <thead className="bg-slate-50 uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Service</th>
                    <th className="px-4 py-3">Dept</th>
                    <th className="px-4 py-3">Location</th>
                    <th className="px-4 py-3">Avg Duration</th>
                    <th className="px-4 py-3">Cap / Officer</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {services.map((s) => (
                    <tr key={s.id}>
                      <th scope="row" className="px-4 py-3 font-bold text-slate-900">
                        {s.serviceName} <span className="font-normal text-slate-500">({s.serviceCode})</span>
                      </th>
                      <td data-label="Dept" className="px-4 py-3">{s.departmentName}</td>
                      <td data-label="Location" className="px-4 py-3">{s.locationName}</td>
                      <td data-label="Avg Duration" className="px-4 py-3 tabular-nums">{s.avgProcessingMinutes} min</td>
                      <td data-label="Cap / Officer" className="px-4 py-3 tabular-nums">{s.slotCapacityPerOfficer}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* ML Model Lab */}
        {tab === 'ml' && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-start gap-3">
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-civic-700 text-white">
                  <BrainCircuit className="h-6 w-6" aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-base font-extrabold text-civic-900">
                    {ml?.algorithm || 'GradientBoostingRegressor'}
                  </h2>
                  <p className="text-xs text-slate-500">
                    Last trained: {ml?.trainedAt ? new Date(ml.trainedAt).toLocaleString() : '—'}
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={retraining}
                onClick={handleRetrain}
                className="inline-flex items-center gap-2 rounded-xl bg-civic-700 px-4 py-2.5 text-xs font-bold text-white hover:bg-civic-600 disabled:opacity-60"
              >
                {retraining ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <RefreshCw className="h-4 w-4" aria-hidden="true" />}
                Retrain with Live Logs
              </button>
            </div>

            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              {[
                { label: 'R² Score', value: ml?.r2 ?? '—' },
                { label: 'MAE (min)', value: ml?.mae ?? '—' },
                { label: 'RMSE (min)', value: ml?.rmse ?? '—' },
                { label: 'Real Logs Blended', value: ml?.historicalSamples ?? 0 },
              ].map((m) => (
                <div key={m.label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                  <p className="text-xs font-semibold text-slate-500">{m.label}</p>
                  <p className="mt-1 text-2xl font-extrabold text-civic-900 tabular-nums">{m.value}</p>
                </div>
              ))}
            </div>

            {ml?.featureImportances && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="mb-3 text-sm font-extrabold text-slate-900">Feature Importances</h3>
                <div className="space-y-2.5">
                  {Object.entries(ml.featureImportances).map(([feat, score]) => (
                    <div key={feat}>
                      <div className="flex justify-between text-xs font-semibold text-slate-700">
                        <span>{feat}</span>
                        <span className="tabular-nums">{(score * 100).toFixed(1)}%</span>
                      </div>
                      <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
                        <div className="h-full rounded-full bg-civic-600" style={{ width: `${Math.min(100, score * 100)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Audit Logs */}
        {tab === 'audit' && (
          <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-100 px-5 py-3.5">
              <h2 id="audit-log-caption" className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
                <ShieldAlert className="h-4 w-4 text-civic-600" aria-hidden="true" />
                Sensitive Operations Audit Trail
              </h2>
            </div>
            <div tabIndex={0} role="region" aria-labelledby="audit-log-caption" className="ss-table-wrapper">
              <table className="ss-table ss-table-stack text-left text-xs">
                <thead className="bg-slate-50 uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Timestamp</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Actor</th>
                    <th className="px-4 py-3">Resource</th>
                    <th className="px-4 py-3">Request ID</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <th scope="row" className="px-4 py-2.5 font-mono text-[11px] font-normal text-slate-600">
                        {new Date(log.timestamp).toLocaleString()}
                      </th>
                      <td data-label="Action" className="px-4 py-2.5 font-bold text-civic-800">{log.action}</td>
                      <td data-label="Actor" className="px-4 py-2.5">{log.actorRole}</td>
                      <td data-label="Resource" className="px-4 py-2.5">{log.resourceType}:{log.resourceId.slice(-6)}</td>
                      <td data-label="Request ID" className="px-4 py-2.5 font-mono text-[11px] text-slate-500">{log.requestId.slice(0, 12)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>

      <Modal open={svcModalOpen} title="Add Government Service" onClose={() => setSvcModalOpen(false)}>
        <form onSubmit={handleCreateService} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="mb-1 block font-semibold">Department</span>
              <select
                value={newSvc.departmentId}
                onChange={(e) => setNewSvc((p) => ({ ...p, departmentId: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Location</span>
              <select
                value={newSvc.locationId}
                onChange={(e) => setNewSvc((p) => ({ ...p, locationId: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
              >
                {locations.map((l) => (
                  <option key={l.id} value={l.id}>{l.name}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="mb-1 block font-semibold">Service Name</span>
              <input
                required
                value={newSvc.serviceName}
                onChange={(e) => setNewSvc((p) => ({ ...p, serviceName: e.target.value }))}
                placeholder="International Permit"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Service Code</span>
              <input
                required
                value={newSvc.serviceCode}
                onChange={(e) => setNewSvc((p) => ({ ...p, serviceCode: e.target.value }))}
                placeholder="RTO-IP"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm uppercase"
              />
            </label>
          </div>
          <label className="block">
            <span className="mb-1 block font-semibold">Description</span>
            <input
              value={newSvc.description}
              onChange={(e) => setNewSvc((p) => ({ ...p, description: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <label className="block">
            <span className="mb-1 block font-semibold">Required Docs (comma-separated)</span>
            <input
              value={newSvc.requiredDocs}
              onChange={(e) => setNewSvc((p) => ({ ...p, requiredDocs: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="mb-1 block font-semibold">Avg Minutes</span>
              <input
                type="number"
                step="0.5"
                min={1}
                value={newSvc.avgProcessingMinutes}
                onChange={(e) => setNewSvc((p) => ({ ...p, avgProcessingMinutes: Number(e.target.value) }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="block">
              <span className="mb-1 block font-semibold">Capacity / Officer</span>
              <input
                type="number"
                min={1}
                value={newSvc.slotCapacityPerOfficer}
                onChange={(e) => setNewSvc((p) => ({ ...p, slotCapacityPerOfficer: Number(e.target.value) }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setSvcModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Cancel
            </button>
            <button type="submit" className="rounded-xl bg-civic-700 px-4 py-2 text-xs font-bold text-white">
              Create Service
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
