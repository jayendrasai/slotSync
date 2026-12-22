import { useCallback, useEffect, useState } from 'react';
import { citizenApi } from '../api/citizen';
import { useToast } from '../context/ToastContext';
import { TopBar } from '../components/layout/TopBar';
import { BookingCard } from '../components/bookings/BookingCard';
import { RescheduleModal } from '../components/bookings/RescheduleModal';
import type { BookingItem } from '../types';

export function MyBookingsPage() {
  const { pushToast } = useToast();
  const [bookings, setBookings] = useState<BookingItem[]>([]);
  const [filter, setFilter] = useState<'active' | 'past' | 'all'>('active');
  const [rescheduleTarget, setRescheduleTarget] = useState<BookingItem | null>(null);
  const [acceptingId, setAcceptingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setBookings(await citizenApi.getMyBookings());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = bookings.filter((b) => {
    const isActive = ['confirmed', 'in_progress', 'reschedule_required'].includes(b.status);
    if (filter === 'active') return isActive;
    if (filter === 'past') return !isActive;
    return true;
  });

  const handleAcceptSuggested = async (booking: BookingItem) => {
    setAcceptingId(booking.id);
    try {
      const updated = await citizenApi.rescheduleBooking(booking.id, { acceptSuggested: true });
      setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
      pushToast({ title: `Confirmed ${updated.tokenNumber}`, message: `Moved to ${updated.appointmentDate}.`, variant: 'success' });
    } catch (err) {
      pushToast({ title: 'Failed', message: err instanceof Error ? err.message : 'Try again.', variant: 'error' });
    } finally {
      setAcceptingId(null);
    }
  };

  const handleCancel = async (booking: BookingItem) => {
    if (!window.confirm(`Cancel token ${booking.tokenNumber}?`)) return;
    try {
      await citizenApi.cancelBooking(booking.id);
      await load();
      pushToast({ title: 'Cancelled', message: `Token ${booking.tokenNumber} released.`, variant: 'info' });
    } catch (err) {
      pushToast({ title: 'Cancel Failed', message: err instanceof Error ? err.message : 'Try again.', variant: 'error' });
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar title="My Bookings" />
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-extrabold text-civic-900">My Bookings</h1>
          <div className="inline-flex rounded-xl bg-white p-1 shadow-sm ring-1 ring-slate-200">
            {(['active', 'past', 'all'] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-bold capitalize ${
                  filter === tab ? 'bg-civic-700 text-white' : 'text-slate-600 hover:bg-slate-50'
                }`}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-52 animate-pulse rounded-2xl bg-slate-200/70" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <p className="mt-6 rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
            No bookings in this view.
          </p>
        ) : (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map((b) => (
              <BookingCard
                key={b.id}
                booking={b}
                acceptingId={acceptingId}
                onAcceptSuggested={handleAcceptSuggested}
                onReschedule={(target) => setRescheduleTarget(target)}
                onCancel={handleCancel}
              />
            ))}
          </div>
        )}
      </main>

      <RescheduleModal
        booking={rescheduleTarget}
        onClose={() => setRescheduleTarget(null)}
        onRescheduled={(updated) => {
          setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
          pushToast({ title: `Rescheduled ${updated.tokenNumber}`, message: `Updated to ${updated.appointmentDate}.`, variant: 'success' });
        }}
      />
    </div>
  );
}
