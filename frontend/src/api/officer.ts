import { apiFetch } from './client';
import type { BookingItem, OfficerProfile, OfficerQueueResponse } from '../types';

export const officerApi = {
  getProfile: () => apiFetch<OfficerProfile>('/api/v1/officer/me'),

  submitAttendance: (status: 'available' | 'absent' | 'on_break', date?: string) =>
    apiFetch<{
      date: string;
      status: string;
      checkInTime: string;
      affectedSlots: Array<Record<string, unknown>>;
      overflowBookingsCount: number;
    }>('/api/v1/officer/attendance', {
      method: 'POST',
      body: JSON.stringify({ status, ...(date ? { date } : {}) }),
    }),

  getQueue: (params?: { serviceId?: string; appointmentDate?: string; slotPeriod?: string }) => {
    const sp = new URLSearchParams();
    if (params?.serviceId) sp.set('serviceId', params.serviceId);
    if (params?.appointmentDate) sp.set('appointmentDate', params.appointmentDate);
    if (params?.slotPeriod) sp.set('slotPeriod', params.slotPeriod);
    const qs = sp.toString();
    return apiFetch<OfficerQueueResponse>(`/api/v1/officer/queue${qs ? `?${qs}` : ''}`);
  },

  callNext: (payload: { serviceId?: string; appointmentDate?: string; slotPeriod?: string }) =>
    apiFetch<BookingItem>('/api/v1/officer/queue/call-next', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  completeBooking: (bookingId: string) =>
    apiFetch<BookingItem>(`/api/v1/officer/bookings/${bookingId}/complete`, {
      method: 'PATCH',
    }),

  markNoShow: (bookingId: string, overrideGrace = false, reason?: string) =>
    apiFetch<BookingItem>(`/api/v1/officer/bookings/${bookingId}/no-show`, {
      method: 'PATCH',
      body: JSON.stringify({ overrideGrace, reason }),
    }),
};
