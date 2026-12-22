import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Coffee,
  LogOut,
  Megaphone,
  RefreshCw,
  UserCheck,
  UserX,
} from 'lucide-react';
import { officerApi } from '../api/officer';
import { useAuth } from '../context/AuthContext';
import { useSocket } from '../context/SocketContext';
import { useToast } from '../context/ToastContext';
import { bookingStatusBadge, priorityBadge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import type { BookingItem, OfficerProfile, OfficerQueueResponse } from '../types';

const SLOT_OPTIONS = [
  { value: '', label: 'All Today Slots' },
  { value: '09:30-11:00', label: '09:30–11:00 AM' },
  { value: '11:00-12:30', label: '11:00–12:30 PM' },
  { value: '13:30-15:00', label: '01:30–03:00 PM' },
  { value: '15:00-16:30', label: '03:00–04:30 PM' },
];

export function OfficerDashboardPage() {
  const { user, logout, refreshProfile } = useAuth();
  const { subscribeSlotChannel, status: wsStatus } = useSocket();
  const { pushToast } = useToast();

  const [profile, setProfile] = useState<OfficerProfile | null>(user as OfficerProfile | null);
  const [queueData, setQueueData] = useState<OfficerQueueResponse | null>(null);
  const [selectedServiceId, setSelectedServiceId] = useState<string>('');
  const [selectedSlot, setSelectedSlot] = useState<string>('11:00-12:30');
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [confirmAbsentOpen, setConfirmAbsentOpen] = useState(false);
  const [inspectBooking, setInspectBooking] = useState<BookingItem | null>(null);
  const [tick, setTick] = useState(0);

  const loadOfficer = useCallback(async () => {
    try {
      const p = await officerApi.getProfile();
      setProfile(p);
      if (!selectedServiceId && p.services?.length) {
        setSelectedServiceId(p.services[0].id);
      }
      return p;
    } catch {
      return null;
    }
  }, [selectedServiceId]);

  const loadQueue = useCallback(async (svcId?: string, slot?: string) => {
    try {
      const data = await officerApi.getQueue({
        serviceId: svcId || undefined,
        slotPeriod: slot || undefined,
      });
      setQueueData(data);
    } catch (err) {
      pushToast({
        title: 'Queue Sync Failed',
        message: err instanceof Error ? err.message : 'Unable to fetch pooled queue.',
        variant: 'error',
      });
    }
  }, [pushToast]);

  useEffect(() => {
    setLoading(true);
    loadOfficer()
      .then((p) => {
        const svc = selectedServiceId || p?.services?.[0]?.id || '';
        if (svc) setSelectedServiceId(svc);
        return loadQueue(svc, selectedSlot);
      })
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selectedServiceId || loading) return;
    loadQueue(selectedServiceId, selectedSlot);
  }, [selectedServiceId, selectedSlot, loadQueue, loading]);

  // Live 1-second tick for 5-minute no-show grace countdowns.
  useEffect(() => {
    const id = window.setInterval(() => setTick((t) => t + 1), 1000);
    return () => window.clearInterval(id);
  }, []);

  // Subscribe to WebSocket queue updates for the selected pooled service + slot.
  useEffect(() => {
    if (!profile?.locationId || !selectedServiceId || !selectedSlot || !queueData?.date) return;
    return subscribeSlotChannel(
      {
        locationId: profile.locationId,
        serviceId: selectedServiceId,
        date: queueData.date,
        slotPeriod: selectedSlot,
      },
      () => {
        loadQueue(selectedServiceId, selectedSlot);
      }
    );
  }, [profile?.locationId, selectedServiceId, selectedSlot, queueData?.date, subscribeSlotChannel, loadQueue]);

  const handleAttendance = async (status: 'available' | 'absent' | 'on_break') => {
    setBusyAction(`att-${status}`);
    try {
      const res = await officerApi.submitAttendance(status);
      setConfirmAbsentOpen(false);
      await loadOfficer();
      await refreshProfile();
      await loadQueue(selectedServiceId, selectedSlot);
      if (status === 'absent') {
        pushToast({
          title: 'Marked Absent · Adaptive Reschedule Complete',
          message:
            res.overflowBookingsCount > 0
              ? `${res.overflowBookingsCount} overflow citizen(s) notified with optimal alternate slots via WebSocket.`
              : 'Active capacity updated; no overflow bookings required rescheduling.',
          variant: 'warning',
          durationMs: 12000,
        });
      } else {
        pushToast({
          title: 'Attendance Updated',
          message: `Status set to ${status.replace('_', ' ')}.`,
          variant: 'success',
        });
      }
    } catch (err) {
      pushToast({
        title: 'Attendance Update Failed',
        message: err instanceof Error ? err.message : 'Unable to update status.',
        variant: 'error',
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleCallNext = async () => {
    setBusyAction('call-next');
    try {
      const called = await officerApi.callNext({
        serviceId: selectedServiceId || undefined,
        slotPeriod: selectedSlot || undefined,
      });
      await loadQueue(selectedServiceId, selectedSlot);
      pushToast({
        title: `Called Token ${called.tokenNumber}`,
        message: `${called.applicantName} summoned to Counter ${profile?.counterNumber ?? 1}.`,
        variant: 'success',
      });
    } catch (err) {
      pushToast({
        title: 'Cannot Call Next',
        message: err instanceof Error ? err.message : 'No waiting tokens.',
        variant: 'info',
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleComplete = async (booking: BookingItem) => {
    setBusyAction(`complete-${booking.id}`);
    try {
      await officerApi.completeBooking(booking.id);
      await loadQueue(selectedServiceId, selectedSlot);
      pushToast({
        title: `Completed ${booking.tokenNumber}`,
        message: 'Rolling service duration updated & queue shifted live.',
        variant: 'success',
      });
    } catch (err) {
      pushToast({
        title: 'Complete Failed',
        message: err instanceof Error ? err.message : 'Error updating booking.',
        variant: 'error',
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleNoShow = async (booking: BookingItem, overrideGrace: boolean) => {
    setBusyAction(`noshow-${booking.id}`);
    try {
      await officerApi.markNoShow(booking.id, overrideGrace);
      await loadQueue(selectedServiceId, selectedSlot);
      pushToast({
        title: `Marked No-Show: ${booking.tokenNumber}`,
        message: 'Queue shifted forward & citizens notified.',
        variant: 'warning',
      });
    } catch (err) {
      pushToast({
        title: 'Grace Period Active',
        message: err instanceof Error ? err.message : 'Wait until grace timer finishes.',
        variant: 'error',
      });
    } finally {
      setBusyAction(null);
    }
  };

  const graceSecondsLeft = (booking: BookingItem): number => {
    void tick;
    if (!booking.graceEndsAt) return 0;
    return Math.max(0, Math.ceil((new Date(booking.graceEndsAt).getTime() - Date.now()) / 1000));
  };

  const checkedInToday = Boolean(profile?.checkedInToday && profile?.dailyAttendance?.status);
  const currentAttStatus = profile?.dailyAttendance?.status;

  // FR-09 Mandatory Daily Attendance Gate before counter queue access
  if (!loading && profile && !checkedInToday) {
    return (
      <div className="min-h-screen bg-slate-50 px-4 py-12">
        <div className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-7 shadow-lg">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-civic-600">
                {profile.departmentName} · {profile.locationName}
              </p>
              <h1 className="mt-1 text-2xl font-extrabold text-civic-900">Daily Attendance Gate</h1>
            </div>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Logout
            </button>
          </div>

          <p className="mt-3 text-sm text-slate-600">
            Welcome, <strong>{profile.name}</strong> ({profile.employeeId}). Before accessing your pooled counter
            queue, mark today&apos;s availability so SlotSync computes accurate capacities.
          </p>

          <div className="mt-6 grid grid-cols-1 gap-3">
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => handleAttendance('available')}
              className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-left hover:bg-emerald-100"
            >
              <UserCheck className="h-6 w-6 text-emerald-700" aria-hidden="true" />
              <div>
                <p className="text-sm font-extrabold text-emerald-900">Available (Check In)</p>
                <p className="text-xs text-emerald-700">Adds +15 capacity per slot across assigned services.</p>
              </div>
            </button>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => handleAttendance('on_break')}
              className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-left hover:bg-amber-100"
            >
              <Coffee className="h-6 w-6 text-amber-700" aria-hidden="true" />
              <div>
                <p className="text-sm font-extrabold text-amber-900">On Break</p>
                <p className="text-xs text-amber-700">Holds daily capacity while temporarily pausing calls.</p>
              </div>
            </button>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => setConfirmAbsentOpen(true)}
              className="flex items-center gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-left hover:bg-red-100"
            >
              <UserX className="h-6 w-6 text-red-700" aria-hidden="true" />
              <div>
                <p className="text-sm font-extrabold text-red-900">Absent Today</p>
                <p className="text-xs text-red-700">Reduces capacity &amp; triggers adaptive citizen rescheduling.</p>
              </div>
            </button>
          </div>
        </div>

        <Modal open={confirmAbsentOpen} title="Confirm Marking Absent?" onClose={() => setConfirmAbsentOpen(false)}>
          <p className="text-sm text-slate-700">
            Marking yourself <strong>Absent</strong> recalculates pooled capacity (<code>15 × activeOfficers</code>) for
            all your assigned services today. Any excess confirmed bookings will immediately shift to{' '}
            <code>reschedule_required</code> and citizens will receive instant WebSocket alerts.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setConfirmAbsentOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => handleAttendance('absent')}
              className="rounded-xl bg-red-600 px-4 py-2 text-xs font-bold text-white hover:bg-red-700"
            >
              Confirm Absent &amp; Reschedule
            </button>
          </div>
        </Modal>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white">
        <div className="h-1 bg-gradient-to-r from-saffron-500 via-white to-emerald-600" aria-hidden="true" />
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-civic-600">
              {profile?.departmentName} · {profile?.locationName} · Counter {profile?.counterNumber ?? 1}
            </p>
            <h1 className="text-lg font-extrabold text-civic-900">
              {profile?.name} <span className="text-xs font-semibold text-slate-500">({profile?.employeeId})</span>
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-xl bg-slate-100 p-1">
              {(['available', 'on_break', 'absent'] as const).map((st) => (
                <button
                  key={st}
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() => (st === 'absent' ? setConfirmAbsentOpen(true) : handleAttendance(st))}
                  className={`rounded-lg px-3 py-1.5 text-xs font-bold capitalize transition-colors ${
                    currentAttStatus === st
                      ? st === 'available'
                        ? 'bg-emerald-600 text-white'
                        : st === 'on_break'
                        ? 'bg-amber-500 text-white'
                        : 'bg-red-600 text-white'
                      : 'text-slate-600 hover:bg-white'
                  }`}
                >
                  {st.replace('_', ' ')}
                </button>
              ))}
            </div>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600">
              WS: {wsStatus}
            </span>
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

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
        {/* Controls & Capacity Strip */}
        <section className="flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label htmlFor="off-filter-svc" className="mb-1 block text-[11px] font-bold uppercase text-slate-500">
                Pooled Service
              </label>
              <select
                id="off-filter-svc"
                value={selectedServiceId}
                onChange={(e) => setSelectedServiceId(e.target.value)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800"
              >
                {(profile?.services || []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.serviceName} ({s.avgProcessingMinutes}m avg)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="off-filter-slot" className="mb-1 block text-[11px] font-bold uppercase text-slate-500">
                Time Slot
              </label>
              <select
                id="off-filter-slot"
                value={selectedSlot}
                onChange={(e) => setSelectedSlot(e.target.value)}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800"
              >
                {SLOT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={() => loadQueue(selectedServiceId, selectedSlot)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {queueData?.capacity && (
              <div className="rounded-xl bg-civic-50 px-3.5 py-2 text-xs font-semibold text-civic-800">
                Active: <strong>{queueData.capacity.activeOfficersCount}</strong> · Capacity:{' '}
                <strong className="tabular-nums">
                  {queueData.capacity.bookedCount}/{queueData.capacity.maxCapacity}
                </strong>
              </div>
            )}
            <button
              type="button"
              disabled={busyAction === 'call-next' || currentAttStatus !== 'available'}
              onClick={handleCallNext}
              className="inline-flex items-center gap-2 rounded-xl bg-civic-700 px-5 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-civic-600 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Megaphone className="h-4 w-4" aria-hidden="true" />
              {busyAction === 'call-next' ? 'Calling...' : 'Call Next Token'}
            </button>
          </div>
        </section>

        {/* Live Pooled Queue Table (accessible responsive wrapper) */}
        <section className="rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-100 px-5 py-3.5">
            <h2 id="officer-queue-caption" className="text-sm font-extrabold text-slate-900">
              Live Pooled Queue ({queueData?.bookings.length ?? 0} tokens)
            </h2>
          </div>

          <div tabIndex={0} role="region" aria-labelledby="officer-queue-caption" className="ss-table-wrapper">
            <table className="ss-table ss-table-stack text-left text-sm">
              <thead className="bg-slate-50 text-xs font-bold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Token</th>
                  <th className="px-4 py-3">Citizen</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Queue / ETA</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(queueData?.bookings || []).map((b) => {
                  const graceLeft = graceSecondsLeft(b);
                  return (
                    <tr key={b.id} className={b.status === 'in_progress' ? 'bg-civic-50/50' : ''}>
                      <th scope="row" className="px-4 py-3 font-extrabold text-civic-900 tabular-nums">
                        {b.tokenNumber}
                        <p className="text-[11px] font-medium text-slate-500">{b.slotDisplayLabel}</p>
                      </th>
                      <td data-label="Citizen" className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{b.applicantName}</p>
                        <button
                          type="button"
                          onClick={() => setInspectBooking(b)}
                          className="text-[11px] font-semibold text-civic-600 hover:underline"
                        >
                          View form data
                        </button>
                      </td>
                      <td data-label="Priority" className="px-4 py-3">
                        {priorityBadge(b.priorityTier)}
                      </td>
                      <td data-label="Queue / ETA" className="px-4 py-3 tabular-nums">
                        {b.status === 'confirmed' ? (
                          <span className="text-xs font-semibold text-slate-700">
                            Pos #{b.queuePosition} · {b.predictedWaitMinutes}m wait
                          </span>
                        ) : (
                          <span className="text-xs text-slate-500">—</span>
                        )}
                      </td>
                      <td data-label="Status" className="px-4 py-3">
                        <div className="flex flex-col items-start gap-1">
                          {bookingStatusBadge(b.status)}
                          {b.status === 'in_progress' && graceLeft > 0 && (
                            <span className="text-[11px] font-semibold text-amber-700 tabular-nums">
                              Grace: {Math.floor(graceLeft / 60)}:{String(graceLeft % 60).padStart(2, '0')}
                            </span>
                          )}
                        </div>
                      </td>
                      <td data-label="Actions" className="px-4 py-3 text-right">
                        {b.status === 'in_progress' && (
                          <div className="inline-flex flex-wrap justify-end gap-2">
                            <button
                              type="button"
                              disabled={busyAction !== null}
                              onClick={() => handleComplete(b)}
                              className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                              Complete
                            </button>
                            <button
                              type="button"
                              disabled={busyAction !== null}
                              onClick={() => handleNoShow(b, false)}
                              className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100"
                            >
                              No-Show
                            </button>
                            {graceLeft > 0 && queueData?.allowGraceOverride && (
                              <button
                                type="button"
                                disabled={busyAction !== null}
                                onClick={() => handleNoShow(b, true)}
                                title="Dev/Demo override for testing No-Show before 5-min grace expires"
                                className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-[11px] font-bold text-amber-800 hover:bg-amber-100"
                              >
                                Override No-Show
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
                {!queueData?.bookings.length && (
                  <tr>
                    <td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">
                      No tokens found for this service and time slot.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      {/* Confirm Absent Dialog */}
      <Modal open={confirmAbsentOpen} title="Trigger Officer Absence Rescheduling?" onClose={() => setConfirmAbsentOpen(false)}>
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" aria-hidden="true" />
          <p>
            Active capacity will immediately recalculate to <strong>15 × remaining officers</strong>. Any confirmed
            tokens exceeding the new capacity will be flagged <code>reschedule_required</code> and receive instant
            WebSocket alerts with an ML-optimized alternative slot.
          </p>
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            onClick={() => setConfirmAbsentOpen(false)}
            className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
          >
            Keep Current Status
          </button>
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => handleAttendance('absent')}
            className="rounded-xl bg-red-600 px-4 py-2 text-xs font-bold text-white hover:bg-red-700"
          >
            Mark Absent &amp; Run Scheduler
          </button>
        </div>
      </Modal>

      {/* Inspect Booking Form Data Modal */}
      <Modal
        open={Boolean(inspectBooking)}
        title={inspectBooking ? `Application Details · ${inspectBooking.tokenNumber}` : 'Details'}
        onClose={() => setInspectBooking(null)}
      >
        {inspectBooking && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-3">
              <p><strong>Name:</strong> {inspectBooking.applicantName}</p>
              <p><strong>Phone:</strong> {inspectBooking.applicantPhone}</p>
              <p><strong>Age:</strong> {inspectBooking.applicantAge ?? 'N/A'}</p>
              <p><strong>Disabled:</strong> {inspectBooking.applicantIsDisabled ? 'Yes' : 'No'}</p>
            </div>
            <div>
              <p className="mb-1.5 font-bold uppercase text-slate-500">Service Form Data</p>
              <pre className="overflow-x-auto rounded-xl bg-slate-900 p-3 text-[11px] text-emerald-300">
                {JSON.stringify(inspectBooking.serviceFormData, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
