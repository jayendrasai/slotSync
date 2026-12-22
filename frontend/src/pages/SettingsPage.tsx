import { Bell, ShieldCheck, Wifi } from 'lucide-react';
import { TopBar } from '../components/layout/TopBar';
import { useSocket } from '../context/SocketContext';
import { useToast } from '../context/ToastContext';

export function SettingsPage() {
  const { status } = useSocket();
  const { history } = useToast();

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar title="Settings" />
      <main className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
        <h1 className="text-2xl font-extrabold text-civic-900">Settings &amp; Diagnostics</h1>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
            <Wifi className="h-4 w-4 text-civic-600" aria-hidden="true" />
            Real-Time Queue Connection
          </h2>
          <p className="mt-2 text-xs text-slate-600">
            WebSocket Status:{' '}
            <strong className={status === 'connected' ? 'text-emerald-700' : 'text-amber-700'}>{status}</strong>. If a
            drop occurs, SlotSync automatically reconnects with exponential backoff and re-syncs queue state via REST.
          </p>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
            <Bell className="h-4 w-4 text-saffron-500" aria-hidden="true" />
            Recent Notification Log ({history.length})
          </h2>
          {history.length === 0 ? (
            <p className="mt-2 text-xs text-slate-500">No notifications received in this session yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {history.map((item) => (
                <li key={item.id} className="py-2.5 text-xs">
                  <p className="font-bold text-slate-900">{item.title}</p>
                  <p className="text-slate-600">{item.message}</p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
            <ShieldCheck className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            Security &amp; Prototype Info
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-slate-600">
            Protected via JWT RBAC, bcrypt password hashing, rate-limited 6-digit OTPs (5-minute TTL), and audit
            logging across all state-changing operations.
          </p>
        </section>
      </main>
    </div>
  );
}
