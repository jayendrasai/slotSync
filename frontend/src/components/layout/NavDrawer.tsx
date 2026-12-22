import { useEffect, useRef } from 'react';
import { CalendarCheck2, Compass, LogOut, Settings, X } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

interface NavDrawerProps {
  open: boolean;
  onClose: () => void;
  triggerRef: React.RefObject<HTMLButtonElement | null>;
}

/** Slide-out navigation drawer using native <dialog> + scroll-snap (Modern Web Guidance). */
export function NavDrawer({ open, onClose, triggerRef }: NavDrawerProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const scrollerRef = useRef<HTMLDivElement | null>(null);
  const sheetRef = useRef<HTMLElement | null>(null);
  const { user, logout } = useAuth();
  const location = useLocation();

  useEffect(() => {
    const dialog = dialogRef.current;
    const scroller = scrollerRef.current;
    const sheet = sheetRef.current;
    if (!dialog || !scroller || !sheet) return;

    const visibleThreshold = 1 / Math.max(window.innerWidth, 1);
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[entries.length - 1];
        if (!entry) return;
        if (entry.intersectionRatio < visibleThreshold && dialog.open) {
          dialog.close();
          triggerRef.current?.setAttribute('aria-expanded', 'false');
          onClose();
        }
        if (entry.intersectionRatio >= 0.99) {
          triggerRef.current?.setAttribute('aria-expanded', 'true');
        }
      },
      { root: dialog, threshold: [visibleThreshold, 1] }
    );
    observer.observe(sheet);

    const onScrollFallback = () => {
      const ratio = Math.max(0, Math.min(1, 1 - scroller.scrollLeft / Math.max(sheet.offsetWidth, 1)));
      dialog.style.setProperty('--drawer-backdrop', String(ratio));
    };
    const supportsTimeline = typeof CSS !== 'undefined' && CSS.supports?.('animation-timeline: scroll()');
    if (!supportsTimeline) {
      scroller.addEventListener('scroll', onScrollFallback, { passive: true });
    }

    return () => {
      observer.disconnect();
      if (!supportsTimeline) {
        scroller.removeEventListener('scroll', onScrollFallback);
      }
    };
  }, [onClose, triggerRef]);

  useEffect(() => {
    const dialog = dialogRef.current;
    const scroller = scrollerRef.current;
    if (!dialog || !scroller) return;

    let cancelled = false;
    if (open && !dialog.open) {
      dialog.showModal();
      const supportsInitial = typeof CSS !== 'undefined' && CSS.supports?.('scroll-initial-target', 'nearest');
      if (!supportsInitial) {
        scroller.scrollTo({ left: scroller.offsetWidth, behavior: 'instant' as ScrollBehavior });
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            if (!cancelled) scroller.scrollTo({ left: 0, behavior: 'auto' });
          })
        );
      } else {
        scroller.scrollTo({ left: 0, behavior: 'auto' });
      }
    } else if (!open && dialog.open) {
      scroller.scrollTo({ left: scroller.offsetWidth, behavior: 'auto' });
    }
    return () => {
      cancelled = true;
    };
  }, [open]);

  const requestSlideClose = () => {
    const scroller = scrollerRef.current;
    if (scroller) {
      scroller.scrollTo({ left: scroller.offsetWidth, behavior: 'auto' });
    } else {
      onClose();
    }
  };

  const navItems = [
    { to: '/app', label: 'Services', icon: Compass },
    { to: '/app/bookings', label: 'My Bookings', icon: CalendarCheck2 },
    { to: '/app/settings', label: 'Settings', icon: Settings },
  ];

  return (
    <dialog
      ref={dialogRef}
      id="slotsync-nav-drawer"
      aria-label="Citizen navigation drawer"
      className="ss-drawer"
      onClick={(e) => {
        if (sheetRef.current && !sheetRef.current.contains(e.target as Node)) {
          requestSlideClose();
        }
      }}
      onCancel={(e) => {
        if (e.cancelable) {
          e.preventDefault();
          requestSlideClose();
        }
      }}
    >
      <div ref={scrollerRef} className="ss-drawer-scroller">
        <nav ref={sheetRef} className="ss-drawer-sheet bg-civic-800 text-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
            <div>
              <p className="text-lg font-extrabold tracking-tight">SlotSync</p>
              <p className="text-xs text-civic-200">Digital Queue Services</p>
            </div>
            <button
              type="button"
              onClick={requestSlideClose}
              aria-label="Close navigation menu"
              className="rounded-lg p-1.5 text-civic-100 hover:bg-white/10"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>

          <div className="px-3 py-4">
            <ul className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = location.pathname === item.to;
                return (
                  <li key={item.to}>
                    <Link
                      to={item.to}
                      onClick={requestSlideClose}
                      className={`flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-semibold transition-colors ${
                        active
                          ? 'bg-white text-civic-800 shadow-sm'
                          : 'text-civic-100 hover:bg-white/10 hover:text-white'
                      }`}
                    >
                      <Icon className="h-5 w-5" aria-hidden="true" />
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>

          <div className="border-t border-white/10 p-4">
            <div className="mb-3 rounded-xl bg-white/5 px-3 py-2.5">
              <p className="truncate text-sm font-semibold text-white">{user?.name}</p>
              <p className="truncate text-xs text-civic-200">{user?.phone}</p>
            </div>
            <button
              type="button"
              onClick={() => {
                requestSlideClose();
                logout();
              }}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/20 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/10"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Logout
            </button>
          </div>
        </nav>
      </div>
    </dialog>
  );
}
