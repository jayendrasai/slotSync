import { useEffect, useState } from 'react';
import { ArrowLeft, CalendarPlus, CheckCircle2, Clock, MapPin, ShieldCheck, Timer, Users } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { citizenApi } from '../api/citizen';
import { TopBar } from '../components/layout/TopBar';
import type { ServiceItem } from '../types';

export function ServiceDetailsPage() {
  const { serviceId = '' } = useParams();
  const [service, setService] = useState<ServiceItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    citizenApi
      .getService(serviceId)
      .then(setService)
      .catch((err) => setError(err instanceof Error ? err.message : 'Service not found.'))
      .finally(() => setLoading(false));
  }, [serviceId]);

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar />
      <main className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
        {service && (
          <Link
            to={`/app/departments/${service.departmentId}?locationId=${encodeURIComponent(service.locationId)}`}
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-civic-700 hover:underline"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to {service.departmentName}
          </Link>
        )}

        {loading ? (
          <div className="mt-6 h-80 animate-pulse rounded-2xl bg-slate-200/70" />
        ) : error || !service ? (
          <p className="mt-6 rounded-xl bg-red-50 p-4 text-sm font-semibold text-red-700">{error || 'Service missing.'}</p>
        ) : (
          <div className="mt-4 space-y-6">
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wide text-civic-600">
                    {service.departmentName} · {service.serviceCode}
                  </p>
                  <h1 className="mt-1 text-2xl font-extrabold text-civic-900">{service.serviceName}</h1>
                  <p className="mt-2 max-w-2xl text-sm text-slate-600">{service.description}</p>
                  <p className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500">
                    <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                    {service.locationName} Office (Pooled Queue)
                  </p>
                </div>

                <Link
                  to={`/app/services/${service.id}/book`}
                  className="inline-flex items-center gap-2 rounded-xl bg-civic-700 px-5 py-3 text-sm font-bold text-white shadow-sm hover:bg-civic-600"
                >
                  <CalendarPlus className="h-4 w-4" aria-hidden="true" />
                  Book Slot
                </Link>
              </div>

              <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                    <Users className="h-4 w-4" aria-hidden="true" />
                    Active Counters Today
                  </p>
                  <p className="mt-1 text-2xl font-extrabold text-emerald-900 tabular-nums">
                    {service.activeCountersCount ?? 0}
                  </p>
                  <p className="text-[11px] text-emerald-700">
                    {(service.activeCountersCount ?? 0) * service.slotCapacityPerOfficer} max seats / slot
                  </p>
                </div>

                <div className="rounded-xl border border-civic-200 bg-civic-50/70 p-4">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-civic-800">
                    <Clock className="h-4 w-4" aria-hidden="true" />
                    Real-Time ML Avg Wait
                  </p>
                  <p className="mt-1 text-2xl font-extrabold text-civic-900 tabular-nums">
                    ~{service.mlAvgWaitMinutes ?? 0} min
                  </p>
                  <p className="text-[11px] text-civic-600">Gradient Boosting Regressor</p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                    <Timer className="h-4 w-4" aria-hidden="true" />
                    Avg Processing Time
                  </p>
                  <p className="mt-1 text-2xl font-extrabold text-slate-900 tabular-nums">
                    {service.avgProcessingMinutes} min
                  </p>
                  <p className="text-[11px] text-slate-500">Rolling counter telemetry</p>
                </div>
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-extrabold text-slate-900">Required Documents Checklist</h2>
              <p className="mt-1 text-xs text-slate-500">Carry originals and photocopies when your token is called.</p>
              <ul className="mt-4 space-y-2.5">
                {service.requiredDocs.map((doc) => (
                  <li key={doc} className="flex items-center gap-2.5 text-sm font-medium text-slate-800">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                    {doc}
                  </li>
                ))}
              </ul>
            </section>

            <section className="flex items-start gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/60 p-5 text-xs text-indigo-900">
              <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-indigo-600" aria-hidden="true" />
              <div>
                <p className="font-bold">Fair Concurrency Priority Rule</p>
                <p className="mt-1 leading-relaxed">
                  If multiple citizens click <strong>Book Now</strong> simultaneously, ties break by Tier 1 (Differently
                  Abled) → Tier 2 (Senior Citizens 60+) → Tier 3 (Standard). Once confirmed, your queue position is
                  locked and never pushed backward by later bookings.
                </p>
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
