import { useCallback, useEffect, useState } from 'react';
import { ArrowRight, CalendarPlus, Clock, MapPin, Users } from 'lucide-react';
import { Link } from 'react-router-dom';
import { citizenApi } from '../api/citizen';
import { useAuth } from '../context/AuthContext';
import { useSocket } from '../context/SocketContext';
import { useToast } from '../context/ToastContext';
import { TopBar } from '../components/layout/TopBar';
import { BookingCard } from '../components/bookings/BookingCard';
import { RescheduleModal } from '../components/bookings/RescheduleModal';
import { DeptIcon } from '../components/common/DeptIcon';
import type { BookingItem, DepartmentItem, LocationItem } from '../types';

export function CitizenHomePage() {
  const { user } = useAuth();
  const { subscribeUserEvents, subscribeSlotChannel, status: wsStatus } = useSocket();
  const { pushToast } = useToast();

  const [bookings, setBookings] = useState<BookingItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [locations, setLocations] = useState<LocationItem[]>([]);
  const [selectedLocation, setSelectedLocation] = useState<string>('');
  const [rescheduleTarget, setRescheduleTarget] = useState<BookingItem | null>(null);
  const [acceptingId, setAcceptingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadBookings = useCallback(async () => {
    try {
      const list = await citizenApi.getMyBookings();
      setBookings(list);
    } catch {
      // handled gracefully via empty state
    }
  }, []);

  const loadDepartments = useCallback(async (locId?: string) => {
    try {
      const depts = await citizenApi.getDepartments(locId || undefined);
      setDepartments(depts);
    } catch {
      // handled gracefully
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    Promise.all([citizenApi.getLocations(), loadBookings()])
      .then(([locs]) => {
        setLocations(locs);
        const primary = locs[0]?.id || '';
        setSelectedLocation(primary);
        return loadDepartments(primary);
      })
      .finally(() => setLoading(false));
  }, [loadBookings, loadDepartments]);

  // Re-sync via REST when WebSocket reconnects (NFR-05).
  useEffect(() => {
    if (wsStatus === 'connected') {
      loadBookings();
    }
  }, [wsStatus, loadBookings]);

  // Subscribe to personal WebSocket notifications.
  useEffect(() => {
    return subscribeUserEvents((msg) => {
      if (msg.event === 'BOOKING_CONFIRMED' || msg.event === 'YOUR_TURN' || msg.event === 'OFFICER_ABSENT_RESCHEDULE') {
        loadBookings();
      }
      if (msg.event === 'YOUR_TURN') {
        pushToast({
          title: `Your Turn! Token ${String(msg.payload.tokenNumber || '')}`,
          message: String(msg.payload.message || 'Please proceed to the counter.'),
          variant: 'success',
          durationMs: 12000,
        });
      }
      if (msg.event === 'OFFICER_ABSENT_RESCHEDULE') {
        const sug = msg.payload.suggestedSlot as { date?: string; displayLabel?: string } | null;
        pushToast({
          title: `Reschedule Needed · ${String(msg.payload.tokenNumber || '')}`,
          message: sug
            ? `Officer unavailable. Suggested: ${sug.date} (${sug.displayLabel}). Tap 1-Tap Accept on your booking card.`
            : 'Officer unavailable. Please choose an alternate slot.',
          variant: 'warning',
          durationMs: 0,
        });
      }
    });
  }, [subscribeUserEvents, loadBookings, pushToast]);

  // Subscribe to live slot queue channels for all active bookings.
  const activeChannelKeys = Array.from(
    new Set(
      bookings
        .filter((b) => b.status === 'confirmed' || b.status === 'in_progress')
        .map((b) => `${b.locationId}|${b.serviceId}|${b.appointmentDate}|${b.slotPeriod}`)
    )
  ).join(',');

  useEffect(() => {
    if (!activeChannelKeys) return;
    const unsubs = activeChannelKeys.split(',').map((raw) => {
      const [locationId, serviceId, date, slotPeriod] = raw.split('|');
      return subscribeSlotChannel({ locationId, serviceId, date, slotPeriod }, (msg) => {
        if (msg.event === 'QUEUE_SHIFTED') {
          const queue = (msg.payload.queue as Array<{ bookingId: string; queuePosition: number; peopleAhead: number; predictedWaitMinutes: number }>) || [];
          setBookings((prev) =>
            prev.map((b) => {
              const hit = queue.find((q) => q.bookingId === b.id);
              return hit
                ? {
                    ...b,
                    queuePosition: hit.queuePosition,
                    peopleAhead: hit.peopleAhead,
                    predictedWaitMinutes: hit.predictedWaitMinutes,
                  }
                : b;
            })
          );
        } else if (msg.event === 'TOKEN_CALLED') {
          loadBookings();
        }
      });
    });
    return () => unsubs.forEach((u) => u());
  }, [activeChannelKeys, subscribeSlotChannel, loadBookings]);

  const handleAcceptSuggested = async (booking: BookingItem) => {
    setAcceptingId(booking.id);
    try {
      const updated = await citizenApi.rescheduleBooking(booking.id, { acceptSuggested: true });
      setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
      pushToast({
        title: `Moved ${updated.tokenNumber}`,
        message: `Confirmed for ${updated.appointmentDate} (${updated.slotDisplayLabel}).`,
        variant: 'success',
      });
    } catch (err) {
      pushToast({
        title: 'Reschedule Failed',
        message: err instanceof Error ? err.message : 'Try picking another slot.',
        variant: 'error',
      });
    } finally {
      setAcceptingId(null);
    }
  };

  const handleCancel = async (booking: BookingItem) => {
    if (!window.confirm(`Cancel token ${booking.tokenNumber} for ${booking.serviceName}?`)) return;
    try {
      await citizenApi.cancelBooking(booking.id);
      await loadBookings();
      pushToast({ title: 'Booking Cancelled', message: `Token ${booking.tokenNumber} released.`, variant: 'info' });
    } catch (err) {
      pushToast({
        title: 'Cancel Failed',
        message: err instanceof Error ? err.message : 'Unable to cancel.',
        variant: 'error',
      });
    }
  };

  const activeBookings = bookings.filter((b) =>
    ['confirmed', 'in_progress', 'reschedule_required'].includes(b.status)
  );

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar />

      <main className="mx-auto max-w-6xl space-y-8 px-4 py-6 sm:px-6">
        {/* Hero My Bookings horizontal scrollable carousel */}
        <section aria-labelledby="my-bookings-heading">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-civic-600">
                Namaste, {user?.name?.split(' ')[0] || 'Citizen'}
              </p>
              <h1 id="my-bookings-heading" className="text-2xl font-extrabold tracking-tight text-civic-900">
                My Bookings
              </h1>
            </div>
            <Link to="/app/bookings" className="inline-flex items-center gap-1 text-xs font-bold text-civic-700 hover:underline">
              View all ({bookings.length})
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>

          {loading ? (
            <div className="flex gap-4 overflow-hidden">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-52 w-[19.5rem] shrink-0 animate-pulse rounded-2xl bg-slate-200/70" />
              ))}
            </div>
          ) : activeBookings.length === 0 ? (
            <div className="flex flex-col items-start justify-between gap-4 rounded-2xl border border-dashed border-slate-300 bg-white p-6 sm:flex-row sm:items-center">
              <div>
                <p className="text-sm font-bold text-slate-900">No active queue tokens yet</p>
                <p className="mt-0.5 text-xs text-slate-500">
                  Pick a government department below to check real-time wait predictions and reserve a 4-day slot.
                </p>
              </div>
              <a
                href="#departments-section"
                className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-civic-700 px-4 py-2.5 text-xs font-bold text-white hover:bg-civic-600"
              >
                <CalendarPlus className="h-4 w-4" aria-hidden="true" />
                Book a Slot
              </a>
            </div>
          ) : (
            <div className="ss-hscroll flex snap-x snap-mandatory gap-4 overflow-x-auto pb-3">
              {activeBookings.map((booking) => (
                <BookingCard
                  key={booking.id}
                  booking={booking}
                  compact
                  acceptingId={acceptingId}
                  onAcceptSuggested={handleAcceptSuggested}
                  onReschedule={(b) => setRescheduleTarget(b)}
                  onCancel={handleCancel}
                />
              ))}
            </div>
          )}
        </section>

        {/* Departments Grid */}
        <section id="departments-section" aria-labelledby="departments-heading">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 id="departments-heading" className="text-xl font-extrabold tracking-tight text-civic-900">
                Government Departments
              </h2>
              <p className="text-xs text-slate-500">Live active counters &amp; ML-predicted wait times.</p>
            </div>

            {locations.length > 0 && (
              <label className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700">
                <MapPin className="h-4 w-4 text-civic-600" aria-hidden="true" />
                <span className="sr-only">Select Office Location</span>
                <select
                  value={selectedLocation}
                  onChange={(e) => {
                    setSelectedLocation(e.target.value);
                    loadDepartments(e.target.value);
                  }}
                  className="bg-transparent font-bold text-civic-800 focus:outline-none"
                >
                  {locations.map((loc) => (
                    <option key={loc.id} value={loc.id}>
                      {loc.name}, {loc.state}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {departments.map((dept) => (
              <Link
                key={dept.id}
                to={`/app/departments/${dept.id}?locationId=${encodeURIComponent(selectedLocation)}`}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition-all hover:-translate-y-0.5 hover:border-civic-300 hover:shadow-md"
              >
                <div>
                  <div className="flex items-start justify-between">
                    <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-civic-50 text-civic-700 transition-colors group-hover:bg-civic-700 group-hover:text-white">
                      <DeptIcon name={dept.icon} className="h-6 w-6" />
                    </span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-bold text-slate-600">
                      {dept.code}
                    </span>
                  </div>
                  <h3 className="mt-4 text-base font-extrabold text-slate-900">{dept.name}</h3>
                  <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-600">{dept.description}</p>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs font-semibold text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <Users className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    {dept.activeOfficersCount} active
                  </span>
                  <span className="inline-flex items-center gap-1 tabular-nums">
                    <Clock className="h-3.5 w-3.5 text-saffron-500" aria-hidden="true" />
                    ~{dept.avgPredictedWaitMinutes} min wait
                  </span>
                  <span className="text-civic-700 group-hover:translate-x-0.5 transition-transform">
                    {dept.serviceCount} services →
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      </main>

      <RescheduleModal
        booking={rescheduleTarget}
        onClose={() => setRescheduleTarget(null)}
        onRescheduled={(updated) => {
          setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
          pushToast({
            title: `Rescheduled ${updated.tokenNumber}`,
            message: `Now confirmed for ${updated.appointmentDate} (${updated.slotDisplayLabel}).`,
            variant: 'success',
          });
        }}
      />
    </div>
  );
}
