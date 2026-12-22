import React from 'react';

type BadgeTone = 'navy' | 'emerald' | 'amber' | 'red' | 'indigo' | 'slate';

const TONE_MAP: Record<BadgeTone, string> = {
  navy: 'bg-civic-50 text-civic-700 border-civic-200',
  emerald: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  amber: 'bg-amber-50 text-amber-800 border-amber-200',
  red: 'bg-red-50 text-red-700 border-red-200',
  indigo: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  slate: 'bg-slate-100 text-slate-700 border-slate-200',
};

export function Badge({
  children,
  tone = 'slate',
  className = '',
}: {
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${TONE_MAP[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function priorityBadge(tier: number) {
  if (tier === 1) return <Badge tone="indigo">Tier 1 · Diff. Abled</Badge>;
  if (tier === 2) return <Badge tone="amber">Tier 2 · Senior 60+</Badge>;
  return <Badge tone="slate">Tier 3 · Standard</Badge>;
}

export function bookingStatusBadge(status: string) {
  switch (status) {
    case 'confirmed':
      return <Badge tone="emerald">Confirmed</Badge>;
    case 'in_progress':
      return <Badge tone="navy">Called · At Counter</Badge>;
    case 'completed':
      return <Badge tone="slate">Completed</Badge>;
    case 'no_show':
      return <Badge tone="red">No-Show</Badge>;
    case 'reschedule_required':
      return <Badge tone="red">Reschedule Needed</Badge>;
    case 'cancelled':
      return <Badge tone="slate">Cancelled</Badge>;
    default:
      return <Badge tone="slate">{status}</Badge>;
  }
}
