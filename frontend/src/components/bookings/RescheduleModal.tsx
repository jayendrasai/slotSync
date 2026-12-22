import { useEffect, useState } from 'react';
import { Loader2, Sparkles } from 'lucide-react';
import { citizenApi } from '../../api/citizen';
import type { BookingItem, ServiceSlotsResponse, SuggestedSlot } from '../../types';
import { Modal } from '../ui/Modal';

interface RescheduleModalProps {
  booking: BookingItem | null;
  onClose: () => void;
  onRescheduled: (updated: BookingItem) => void;
}

export function RescheduleModal({ booking, onClose, onRescheduled }: RescheduleModalProps) {
  const [slotsData, setSlotsData] = useState<ServiceSlotsResponse | null>(null);
  const [selectedDay, setSelectedDay] = useState(0);
  const [suggestion, setSuggestion] = useState<SuggestedSlot | null>(null);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!booking) return;
    setLoading(true);
    setError('');
    setSelectedDay(0);
    setSuggestion(booking.suggestedSlot);
    Promise.all([
      citizenApi.getServiceSlots(booking.serviceId),
      booking.suggestedSlot ? Promise.resolve({ suggestedSlot: booking.suggestedSlot }) : citizenApi.getSuggestions(booking.id),
    ])
      .then(([slotsRes, sugRes]) => {
        setSlotsData(slotsRes);
        setSuggestion(sugRes.suggestedSlot);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load alternate slots.'))
      .finally(() => setLoading(false));
  }, [booking]);

  const moveBooking = async (payload: { acceptSuggested?: boolean; appointmentDate?: string; slotPeriod?: string }) => {
    if (!booking) return;
    setSubmitting(true);
    setError('');
    try {
      const updated = await citizenApi.rescheduleBooking(booking.id, payload);
      onRescheduled(updated);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reschedule.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={Boolean(booking)}
      title={booking ? `Reschedule · ${booking.tokenNumber}` : 'Reschedule Booking'}
      onClose={onClose}
      maxWidthClass="max-w-xl"
    >
      {booking && (
        <div className="space-y-4">
          <p className="text-xs text-slate-600">
            Currently booked: <strong>{booking.serviceName}</strong> on{' '}
            <strong>
              {booking.appointmentDate} ({booking.slotDisplayLabel})
            </strong>
          </p>

          {suggestion && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5">
              <div className="min-w-0 flex-1">
                <p className="flex items-center gap-1.5 text-xs font-bold text-emerald-800">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  Adaptive ML Recommendation
                </p>
                <p className="mt-1 text-sm font-bold text-slate-900">
                  {suggestion.date} · {suggestion.displayLabel}
                </p>
                <p className="text-xs text-slate-600">{suggestion.reason}</p>
              </div>
              <button
                type="button"
                disabled={submitting}
                onClick={() =>
                  moveBooking({
                    appointmentDate: suggestion.date,
                    slotPeriod: suggestion.slotPeriod,
                  })
                }
                className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                {submitting ? 'Moving...' : 'Accept Recommended'}
              </button>
            </div>
          )}

          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-civic-700" />
            </div>
          ) : slotsData ? (
            <div>
              <div className="mb-3 flex gap-2 overflow-x-auto pb-1">
                {slotsData.days.map((d, idx) => (
                  <button
                    key={d.date}
                    type="button"
                    onClick={() => setSelectedDay(idx)}
                    className={`shrink-0 rounded-xl border px-3 py-1.5 text-xs font-semibold ${
                      selectedDay === idx
                        ? 'border-civic-700 bg-civic-700 text-white'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    {d.dayLabel}
                  </button>
                ))}
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {slotsData.days[selectedDay]?.slots.map((s) => {
                  const isCurrent =
                    slotsData.days[selectedDay].date === booking.appointmentDate && s.slotPeriod === booking.slotPeriod;
                  const disabled = s.isLunchBreak || s.isPast || s.seatsLeft <= 0 || isCurrent || submitting;
                  return (
                    <button
                      key={s.slotPeriod}
                      type="button"
                      disabled={disabled}
                      onClick={() =>
                        moveBooking({
                          appointmentDate: slotsData.days[selectedDay].date,
                          slotPeriod: s.slotPeriod,
                        })
                      }
                      className={`rounded-xl border p-3 text-left transition-colors ${
                        disabled
                          ? 'cursor-not-allowed border-slate-200 bg-slate-50 opacity-60'
                          : 'border-slate-200 bg-white hover:border-civic-500 hover:bg-civic-50'
                      }`}
                    >
                      <p className="text-sm font-bold text-slate-900">{s.displayLabel}</p>
                      <p className="mt-0.5 text-xs text-slate-600">
                        {s.isLunchBreak
                          ? 'Lunch Break'
                          : isCurrent
                          ? 'Current Slot'
                          : s.isPast
                          ? 'Ended'
                          : `${s.seatsLeft}/${s.maxCapacity} seats · ~${s.predictedWaitMinutes} min wait`}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : null}

          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">{error}</p>}
        </div>
      )}
    </Modal>
  );
}
