import { useRef, useState } from 'react';
import { Menu, UserCircle2, Wifi, WifiOff } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useSocket } from '../../context/SocketContext';
import { NavDrawer } from './NavDrawer';

export function TopBar({ title }: { title?: string }) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const { status } = useSocket();

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="h-1 bg-gradient-to-r from-saffron-500 via-white to-emerald-600" aria-hidden="true" />
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              ref={triggerRef}
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={drawerOpen}
              aria-controls="slotsync-nav-drawer"
              className="rounded-lg p-2 text-slate-700 hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-civic-700"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <Link to="/app" className="flex items-center gap-2">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-civic-700 text-xs font-extrabold text-white">
                SS
              </span>
              <div className="leading-tight">
                <p className="text-sm font-extrabold tracking-tight text-civic-800">{title || 'SlotSync'}</p>
                <p className="hidden text-[11px] font-medium text-slate-500 sm:block">Smart Queue &amp; Scheduling</p>
              </div>
            </Link>
          </div>

          <div className="flex items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${
                status === 'connected'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                  : 'border-amber-200 bg-amber-50 text-amber-700'
              }`}
              title={`Real-time updates: ${status}`}
            >
              {status === 'connected' ? (
                <Wifi className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span className="hidden sm:inline">{status === 'connected' ? 'Live' : 'Syncing'}</span>
            </span>

            <Link
              to="/app/profile"
              aria-label="Open user profile"
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 p-1.5 text-civic-700 hover:bg-civic-50"
            >
              <UserCircle2 className="h-6 w-6" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>

      <NavDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} triggerRef={triggerRef} />
    </>
  );
}
