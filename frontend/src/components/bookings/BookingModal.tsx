import { useEffect, useState } from 'react';
import { Loader2, ShieldCheck } from 'lucide-react';
import type { BookingItem, ServiceItem, SlotItem, UserProfile } from '../../types';
import { citizenApi } from '../../api/citizen';
import { Modal } from '../ui/Modal';
import { Badge } from '../ui/Badge';

interface BookingModalProps {
  open: boolean;
  onClose: () => void;
  service: ServiceItem;
  date: string;
  slot: SlotItem | null;
  profile: UserProfile;
  onBooked: (booking: BookingItem) => void;
}

export function BookingModal({
  open,
  onClose,
  service,
  date,
  slot,
  profile,
  onBooked,
}: BookingModalProps) {
  const [name, setName] = useState(profile.name);
  const [phone, setPhone] = useState(profile.phone);
  const [age, setAge] = useState<string>(profile.age ? String(profile.age) : '');
  const [isDisabled, setIsDisabled] = useState(profile.isDisabled);
  const [updateProfile, setUpdateProfile] = useState(false);
  const [formData, setFormData] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (open) {
      setName(profile.name);
      setPhone(profile.phone);
      setAge(profile.age ? String(profile.age) : '');
      setIsDisabled(profile.isDisabled);
      setUpdateProfile(false);
      const defaults: Record<string, string> = {};
      (service.formFields || []).forEach((f) => {
        defaults[f.name] = f.type === 'select' && f.options?.length ? f.options[0] : '';
      });
      setFormData(defaults);
      setError('');
    }
  }, [open, profile, service]);

  const previewTier = isDisabled
    ? { label: 'Tier 1 · Differently Abled', tone: 'indigo' as const }
    : Number(age) >= 60
    ? { label: 'Tier 2 · Senior Citizen (60+)', tone: 'amber' as const }
    : { label: 'Tier 3 · Standard', tone: 'slate' as const };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!slot) return;
    setError('');
    setSubmitting(true);
    try {
      const booking = await citizenApi.createBooking({
        serviceId: service.id,
        locationId: service.locationId,
        appointmentDate: date,
        slotPeriod: slot.slotPeriod,
        applicantName: name.trim(),
        applicantPhone: phone.trim(),
        applicantAge: age ? Number(age) : null,
        applicantIsDisabled: isDisabled,
        updateProfile,
        serviceFormData: formData,
      });
      onBooked(booking);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Booking failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal open={open && Boolean(slot)} title={`Confirm Slot · ${service.serviceName}`} onClose={onClose}>
      {slot && (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-civic-100 bg-civic-50 p-3 text-xs">
            <div>
              <p className="font-bold text-civic-800">
                {date} · {slot.displayLabel}
              </p>
              <p className="text-slate-600">
                {service.locationName} · {slot.seatsLeft} seats left · Est. wait{' '}
                <strong className="text-emerald-700">{slot.predictedWaitMinutes} min</strong>
              </p>
            </div>
            <Badge tone={previewTier.tone}>{previewTier.label}</Badge>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="bk-name" className="mb-1 block text-xs font-semibold text-slate-700">
                Applicant Name
              </label>
              <input
                id="bk-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
              />
            </div>
            <div>
              <label htmlFor="bk-phone" className="mb-1 block text-xs font-semibold text-slate-700">
                Mobile Number
              </label>
              <input
                id="bk-phone"
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
              />
            </div>
            <div>
              <label htmlFor="bk-age" className="mb-1 block text-xs font-semibold text-slate-700">
                Age (60+ qualifies for Tier 2)
              </label>
              <input
                id="bk-age"
                type="number"
                min={1}
                max={120}
                value={age}
                onChange={(e) => setAge(e.target.value)}
                placeholder="e.g. 28"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
              />
            </div>
            <div className="flex items-end pb-1.5">
              <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                <input
                  type="checkbox"
                  checked={isDisabled}
                  onChange={(e) => setIsDisabled(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-civic-700 focus:ring-civic-500"
                />
                Differently Abled (Tier 1)
              </label>
            </div>
          </div>

          <label className="flex cursor-pointer items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={updateProfile}
              onChange={(e) => setUpdateProfile(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-civic-700 focus:ring-civic-500"
            />
            Update my profile with these details (Name, Age, Disability Status)
          </label>

          {(service.formFields || []).length > 0 && (
            <div className="space-y-3 border-t border-slate-100 pt-3">
              <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Service-Specific Details</p>
              {(service.formFields || []).map((field) => (
                <div key={field.name}>
                  <label htmlFor={`sf-${field.name}`} className="mb-1 block text-xs font-semibold text-slate-700">
                    {field.label} {field.required && <span className="text-red-500">*</span>}
                  </label>
                  {field.type === 'select' ? (
                    <select
                      id={`sf-${field.name}`}
                      required={field.required}
                      value={formData[field.name] || ''}
                      onChange={(e) => setFormData((prev) => ({ ...prev, [field.name]: e.target.value }))}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                    >
                      {(field.options || []).map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      id={`sf-${field.name}`}
                      type="text"
                      required={field.required}
                      placeholder={field.placeholder}
                      value={formData[field.name] || ''}
                      onChange={(e) => setFormData((prev) => ({ ...prev, [field.name]: e.target.value }))}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
                    />
                  )}
                </div>
              ))}
            </div>
          )}

          <p className="flex items-start gap-2 rounded-lg bg-emerald-50/70 p-2.5 text-[11px] text-emerald-800">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
            Non-degrading queue guarantee: once confirmed, your locked queue position will never be pushed back by
            later bookings.
          </p>

          {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">{error}</p>}

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-xl bg-civic-700 px-5 py-2 text-sm font-bold text-white hover:bg-civic-600 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
              Book Now
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}
