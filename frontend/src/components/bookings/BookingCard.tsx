import { AlertTriangle, ArrowRightLeft, Clock, MapPin, Users, Zap } from 'lucide-react';
import type { BookingItem } from '../../types';
import { bookingStatusBadge, priorityBadge } from '../ui/Badge';

interface BookingCardProps {
  booking: BookingItem;
  onReschedule: (booking: BookingItem) => void;
  onAcceptSuggested: (booking: BookingItem) => void;
  onCancel?: (booking: BookingItem) => void;
  acceptingId?: string | null;
  compact?: boolean;
}

export function BookingCard({
  booking,
  onReschedule,
  onAcceptSuggested,
  onCancel,
  acceptingId,
  compact = false,
}: BookingCardProps) {
  const needsReschedule = booking.status === 'reschedule_required';
  const canModify = booking.status === 'confirmed' || needsReschedule;
  const isBusy = acceptingId === booking.id;

  return (
    <article
      className={`flex flex-col justify-between rounded-2xl border p-4 shadow-sm transition-shadow hover:shadow-md ${
        needsReschedule
          ? 'border-red-300 bg-red-50/70'
          : booking.status === 'in_progress'
          ? 'border-civic-500 bg-civic-50/60 ring-1 ring-civic-500/20'
          : 'border-slate-200 bg-white'
      } ${compact ? 'w-[19.5rem] shrink-0 snap-start' : 'w-full'}`}
    >
      <div>
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              {booking.departmentName}
            </p>
            <p className="mt-0.5 text-2xl font-extrabold tracking-tight text-civic-800 tabular-nums">
              {booking.tokenNumber}
            </p>
          </div>
          {bookingStatusBadge(booking.status)}
        </div>

        <h3 className="mt-2 truncate text-sm font-bold text-slate-900">{booking.serviceName}</h3>

        <div className="mt-2 space-y-1 text-xs text-slate-600">
          <p className="flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            <span className="font-medium">
              {booking.appointmentDate} · {booking.slotDisplayLabel}
            </span>
          </p>
          <p className="flex items-center gap-1.5">
            <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            <span>{booking.locationName}</span>
          </p>
        </div>

        {booking.status === 'confirmed' && (
          <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-2.5 text-center">
            <div>
              <p className="text-[10px] font-semibold uppercase text-slate-500">Queue Pos</p>
              <p className="text-lg font-extrabold text-civic-800 tabular-nums">#{booking.queuePosition ?? '-'}</p>
              <p className="flex items-center justify-center gap-1 text-[10px] text-slate-500">
                <Users className="h-3 w-3" aria-hidden="true" />
                {booking.peopleAhead} ahead
              </p>
            </div>
            <div className="border-l border-slate-200">
              <p className="text-[10px] font-semibold uppercase text-slate-500">ML Est. Wait</p>
              <p className="text-lg font-extrabold text-emerald-700 tabular-nums">
                {booking.predictedWaitMinutes}
                <span className="ml-0.5 text-xs font-semibold">min</span>
              </p>
              <p className="text-[10px] text-slate-500">Live updated</p>
            </div>
          </div>
        )}

        {booking.status === 'in_progress' && (
          <div className="mt-3 rounded-xl bg-civic-700 p-3 text-center text-white">
            <p className="text-xs font-semibold uppercase tracking-wide text-civic-100">Please Proceed Now</p>
            <p className="mt-0.5 text-lg font-extrabold tabular-nums">
              Counter {booking.assignedCounterNumber ?? 1}
            </p>
          </div>
        )}

        {needsReschedule && (
          <div className="mt-3 rounded-xl border border-red-200 bg-white p-2.5 text-xs">
            <p className="flex items-center gap-1.5 font-bold text-red-700">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              Officer Absent — Action Needed
            </p>
            {booking.suggestedSlot ? (
              <p className="mt-1 text-slate-700">
                Suggested:{' '}
                <strong className="text-slate-900">
                  {booking.suggestedSlot.date} ({booking.suggestedSlot.displayLabel})
                </strong>{' '}
                · {booking.suggestedSlot.predictedWaitMinutes} min wait
              </p>
            ) : (
              <p className="mt-1 text-slate-600">No auto-slot left in 4 days. Tap Reschedule to review options.</p>
            )}
          </div>
        )}

        <div className="mt-2.5">{priorityBadge(booking.priorityTier)}</div>
      </div>

      {canModify && (
        <div className="mt-3.5 flex flex-col gap-2">
          {needsReschedule && booking.suggestedSlot && (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onAcceptSuggested(booking)}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              <Zap className="h-3.5 w-3.5" aria-hidden="true" />
              {isBusy ? 'Confirming...' : '1-Tap Accept Suggested Slot'}
            </button>
          )}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onReschedule(booking)}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-civic-200 bg-white px-3 py-2 text-xs font-semibold text-civic-700 hover:bg-civic-50"
            >
              <ArrowRightLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Reschedule
            </button>
            {onCancel && (
              <button
                type="button"
                onClick={() => onCancel(booking)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:border-red-200 hover:bg-red-50 hover:text-red-700"
              >
                Cancel
              </button>
            )}
          </div>
        </div>
      )}
    </article>
  );
}
