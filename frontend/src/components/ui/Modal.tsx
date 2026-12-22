import React, { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';

interface ModalProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  maxWidthClass?: string;
  lightDismiss?: boolean;
}

/** Accessible native modal <dialog> wrapper following Modern Web Guidance. */
export function Modal({
  open,
  title,
  onClose,
  children,
  maxWidthClass = 'max-w-lg',
  lightDismiss = true,
}: ModalProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const pressedOutsideRef = useRef(false);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  const handleClose = () => {
    const dialog = dialogRef.current;
    if (dialog) dialog.returnValue = '';
    onClose();
  };

  const isOutside = (event: React.PointerEvent<HTMLDialogElement>, dialog: HTMLDialogElement) => {
    const rect = dialog.getBoundingClientRect();
    return (
      event.clientX < rect.left ||
      event.clientX > rect.right ||
      event.clientY < rect.top ||
      event.clientY > rect.bottom
    );
  };

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={handleClose}
      onPointerDown={(e) => {
        if (!lightDismiss || !dialogRef.current) return;
        pressedOutsideRef.current = isOutside(e, dialogRef.current);
      }}
      onPointerUp={(e) => {
        if (!lightDismiss || !dialogRef.current) return;
        if (pressedOutsideRef.current && isOutside(e, dialogRef.current)) {
          dialogRef.current.close();
        }
        pressedOutsideRef.current = false;
      }}
      className={`w-[calc(100vw-2rem)] ${maxWidthClass} rounded-2xl border border-slate-200 bg-white p-0 shadow-2xl`}
    >
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
        <h1 id={titleId} className="text-lg font-bold text-slate-900">
          {title}
        </h1>
        <button
          type="button"
          onClick={() => dialogRef.current?.close()}
          aria-label="Close dialog"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>
      <div className="max-h-[80vh] overflow-y-auto px-5 py-4">{children}</div>
    </dialog>
  );
}
