import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, CheckCircle2, Clock, Coffee, Users } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { citizenApi } from '../api/citizen';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { TopBar } from '../components/layout/TopBar';
import { BookingModal } from '../components/bookings/BookingModal';
import type { BookingItem, ServiceItem, ServiceSlotsResponse, SlotItem, UserProfile } from '../types';

export function SlotBookingPage() {
  const { serviceId = '' } = useParams();
  const { user, refreshProfile } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const [service, setService] = useState<ServiceItem | null>(null);
  const [slotsData, setSlotsData] = useState<ServiceSlotsResponse | null>(null);
  const [selectedDayIdx, setSelectedDayIdx] = useState(0);
  const [activeSlot, setActiveSlot] = useState<SlotItem | null>(null);
  const [confirmedBooking, setConfirmedBooking] = useState<BookingItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = useCallback(async () => {
    try {
      const [svc, grid] = await Promise.all([
        citizenApi.getService(serviceId),
        citizenApi.getServiceSlots(serviceId),
      ]);
      setService(svc);
      setSlotsData(grid);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load slot grid.');
    } finally {
      setLoading(false);
    }
  }, [serviceId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const currentDay = slotsData?.days[selectedDayIdx];

  const loadColor = (level: SlotItem['loadLevel']) => {
    switch (level) {
      case 'low':
        return 'bg-emerald-500';
      case 'moderate':
        return 'bg-amber-500';
      case 'high':
        return 'bg-orange-500';
      case 'full':
        return 'bg-red-500';
      default:
        return 'bg-slate-300';
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar />
      <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        <Link
          to={`/app/services/${serviceId}`}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-civic-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Service Details
        </Link>

        {confirmedBooking ? (
          <section className="mx-auto mt-6 max-w-lg rounded-2xl border border-emerald-200 bg-white p-6 text-center shadow-sm">
            <CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" aria-hidden="true" />
            <h1 className="mt-3 text-xl font-extrabold text-slate-900">Slot Confirmed!</h1>
            <p className="mt-1 text-xs text-slate-600">{confirmedBooking.serviceName} · {confirmedBooking.locationName}</p>
            <div className="mt-4 rounded-2xl bg-civic-800 p-5 text-white">
              <p className="text-xs font-semibold uppercase tracking-wider text-civic-200">Your Token Number</p>
              <p className="mt-1 text-4xl font-extrabold tracking-tight tabular-nums">
                {confirmedBooking.tokenNumber}
              </p>
              <div className="mt-4 grid grid-cols-3 gap-2 border-t border-white/15 pt-3 text-xs">
                <div>
                  <p className="text-civic-200">Date</p>
                  <p className="font-bold">{confirmedBooking.appointmentDate}</p>
                </div>
                <div>
                  <p className="text-civic-200">Queue Pos</p>
                  <p className="font-bold tabular-nums">#{confirmedBooking.queuePosition}</p>
                </div>
                <div>
                  <p className="text-civic-200">Est. Wait</p>
                  <p className="font-bold tabular-nums">{confirmedBooking.predictedWaitMinutes} min</p>
                </div>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-500">{confirmedBooking.slotDisplayLabel}</p>
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <button
                type="button"
                onClick={() => navigate('/app')}
                className="rounded-xl bg-civic-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-civic-600"
              >
                Track Live on Home
              </button>
              <button
                type="button"
                onClick={() => {
                  setConfirmedBooking(null);
                  loadData();
                }}
                className="rounded-xl border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700"
              >
                Book Another
              </button>
            </div>
          </section>
        ) : loading ? (
          <div className="mt-6 h-96 animate-pulse rounded-2xl bg-slate-200/70" />
        ) : error || !slotsData || !service ? (
          <p className="mt-6 rounded-xl bg-red-50 p-4 text-sm font-semibold text-red-700">{error}</p>
        ) : (
          <div className="mt-4 space-y-6">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-civic-600">
                {slotsData.departmentName} · {slotsData.locationName}
              </p>
              <h1 className="mt-1 text-2xl font-extrabold text-civic-900">
                4-Day Slot Booking — {slotsData.serviceName}
              </h1>
              <p className="mt-1 text-xs text-slate-600">
                Capacity formula: <strong>{slotsData.slotCapacityPerOfficer} seats × active pooled officers</strong>.
                Currently {slotsData.activeOfficersCount} active officers today.
              </p>
            </div>

            {/* 4-Day Date Selector */}
            <div role="tablist" aria-label="Select appointment date" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {slotsData.days.map((day, idx) => {
                const openSeats = day.slots.reduce((acc, s) => acc + (s.isLunchBreak || s.isPast ? 0 : s.seatsLeft), 0);
                const selected = idx === selectedDayIdx;
                return (
                  <button
                    key={day.date}
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    onClick={() => setSelectedDayIdx(idx)}
                    className={`rounded-2xl border p-3.5 text-left transition-all ${
                      selected
                        ? 'border-civic-700 bg-civic-700 text-white shadow-md'
                        : 'border-slate-200 bg-white text-slate-800 hover:border-civic-300'
                    }`}
                  >
                    <p className={`text-xs font-bold ${selected ? 'text-civic-100' : 'text-slate-500'}`}>
                      {day.date}
                    </p>
                    <p className="mt-0.5 text-base font-extrabold">{day.dayLabel}</p>
                    <p className={`mt-1 text-[11px] font-semibold ${selected ? 'text-emerald-300' : 'text-emerald-700'}`}>
                      {openSeats} total seats left
                    </p>
                  </button>
                );
              })}
            </div>

            {/* Slot Cards */}
            {currentDay && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {currentDay.slots.map((slot) => {
                  const disabled = slot.isLunchBreak || slot.isPast || slot.seatsLeft <= 0 || slot.activeOfficersCount <= 0;
                  const fillPct = slot.maxCapacity > 0 ? Math.min(100, Math.round((slot.bookedCount / slot.maxCapacity) * 100)) : 0;

                  return (
                    <button
                      key={slot.slotPeriod}
                      type="button"
                      disabled={disabled}
                      onClick={() => setActiveSlot(slot)}
                      className={`flex flex-col justify-between rounded-2xl border p-5 text-left transition-all ${
                        slot.isLunchBreak
                          ? 'cursor-not-allowed border-dashed border-amber-300 bg-amber-50/50 text-amber-900'
                          : disabled
                          ? 'cursor-not-allowed border-slate-200 bg-slate-100/80 opacity-65'
                          : 'border-slate-200 bg-white shadow-sm hover:-translate-y-0.5 hover:border-civic-500 hover:shadow-md'
                      }`}
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <p className="text-base font-extrabold text-slate-900">{slot.displayLabel}</p>
                          {slot.isLunchBreak && <Coffee className="h-5 w-5 text-amber-600" aria-hidden="true" />}
                        </div>

                        {slot.isLunchBreak ? (
                          <p className="mt-3 text-xs font-semibold text-amber-800">
                            Lunch Break — Booking Disabled
                          </p>
                        ) : (
                          <>
                            <div className="mt-3 flex items-center justify-between text-xs font-semibold">
                              <span className="inline-flex items-center gap-1 text-slate-700">
                                <Users className="h-3.5 w-3.5 text-civic-600" aria-hidden="true" />
                                {slot.activeOfficersCount} officer{slot.activeOfficersCount === 1 ? '' : 's'}
                              </span>
                              <span className="tabular-nums text-emerald-700">
                                {slot.seatsLeft} / {slot.maxCapacity} left
                              </span>
                            </div>
                            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                              <div className={`h-full rounded-full ${loadColor(slot.loadLevel)}`} style={{ width: `${fillPct}%` }} />
                            </div>
                          </>
                        )}
                      </div>

                      {!slot.isLunchBreak && (
                        <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
                          <span className="inline-flex items-center gap-1 font-semibold text-slate-600 tabular-nums">
                            <Clock className="h-3.5 w-3.5 text-saffron-500" aria-hidden="true" />
                            ~{slot.predictedWaitMinutes} min ML wait
                          </span>
                          <span className={`font-bold ${disabled ? 'text-slate-400' : 'text-civic-700'}`}>
                            {slot.isPast ? 'Ended' : slot.seatsLeft <= 0 ? 'Full' : 'Select →'}
                          </span>
                        </div>
                      )}
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </main>

      {service && currentDay && user && (
        <BookingModal
          open={Boolean(activeSlot)}
          onClose={() => setActiveSlot(null)}
          service={service}
          date={currentDay.date}
          slot={activeSlot}
          profile={user as UserProfile}
          onBooked={async (booking) => {
            setActiveSlot(null);
            setConfirmedBooking(booking);
            await refreshProfile();
            pushToast({
              title: `Token ${booking.tokenNumber} Locked`,
              message: `Position #${booking.queuePosition} confirmed (~${booking.predictedWaitMinutes} min wait).`,
              variant: 'success',
            });
          }}
        />
      )}
    </div>
  );
}
