import { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, Clock, FileCheck2, Users } from 'lucide-react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { citizenApi } from '../api/citizen';
import { TopBar } from '../components/layout/TopBar';
import type { ServiceItem } from '../types';

export function DepartmentServicesPage() {
  const { deptId = '' } = useParams();
  const [params] = useSearchParams();
  const locationId = params.get('locationId') || undefined;
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    citizenApi
      .getDepartmentServices(deptId, locationId)
      .then(setServices)
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load services.'))
      .finally(() => setLoading(false));
  }, [deptId, locationId]);

  const deptName = services[0]?.departmentName || 'Department Services';
  const locName = services[0]?.locationName;

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar />
      <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        <Link to="/app" className="inline-flex items-center gap-1.5 text-sm font-semibold text-civic-700 hover:underline">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          All Departments
        </Link>

        <div className="mt-4">
          <h1 className="text-2xl font-extrabold tracking-tight text-civic-900">{deptName}</h1>
          {locName && <p className="text-xs font-medium text-slate-500">Pooled office location: {locName}</p>}
        </div>

        {loading ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-40 animate-pulse rounded-2xl bg-slate-200/70" />
            ))}
          </div>
        ) : error ? (
          <p className="mt-6 rounded-xl bg-red-50 p-4 text-sm font-semibold text-red-700">{error}</p>
        ) : (
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            {services.map((svc) => (
              <Link
                key={svc.id}
                to={`/app/services/${svc.id}`}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition-all hover:border-civic-400 hover:shadow-md"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="text-base font-extrabold text-slate-900">{svc.serviceName}</h2>
                    <span className="rounded-md bg-civic-50 px-2 py-0.5 text-[10px] font-bold text-civic-700">
                      {svc.serviceCode}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{svc.description}</p>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs font-semibold text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <Users className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    {svc.activeCountersCount ?? 0} counters
                  </span>
                  <span className="inline-flex items-center gap-1 tabular-nums">
                    <Clock className="h-3.5 w-3.5 text-saffron-500" aria-hidden="true" />
                    ~{svc.mlAvgWaitMinutes ?? 0} min ML wait
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <FileCheck2 className="h-3.5 w-3.5 text-civic-500" aria-hidden="true" />
                    {svc.requiredDocs.length} docs
                  </span>
                  <span className="inline-flex items-center gap-1 text-civic-700">
                    Details <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
