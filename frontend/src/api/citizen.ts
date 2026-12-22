import { apiFetch } from './client';
import type {
  BookingItem,
  DepartmentItem,
  LocationItem,
  ServiceItem,
  ServiceSlotsResponse,
  SuggestedSlot,
} from '../types';

export const citizenApi = {
  getLocations: () => apiFetch<LocationItem[]>('/api/v1/locations', { skipAuth: true }),

  getDepartments: (locationId?: string) => {
    const q = locationId ? `?locationId=${encodeURIComponent(locationId)}` : '';
    return apiFetch<DepartmentItem[]>(`/api/v1/departments${q}`, { skipAuth: true });
  },

  getDepartmentServices: (deptId: string, locationId?: string) => {
    const q = locationId ? `?locationId=${encodeURIComponent(locationId)}` : '';
    return apiFetch<ServiceItem[]>(`/api/v1/departments/${deptId}/services${q}`, { skipAuth: true });
  },

  getService: (serviceId: string) =>
    apiFetch<ServiceItem>(`/api/v1/services/${serviceId}`, { skipAuth: true }),

  getServiceSlots: (serviceId: string) =>
    apiFetch<ServiceSlotsResponse>(`/api/v1/services/${serviceId}/slots`, { skipAuth: true }),

  createBooking: (payload: {
    serviceId: string;
    locationId: string;
    appointmentDate: string;
    slotPeriod: string;
    applicantName: string;
    applicantPhone: string;
    applicantAge: number | null;
    applicantIsDisabled: boolean;
    updateProfile: boolean;
    serviceFormData: Record<string, string>;
  }) =>
    apiFetch<BookingItem>('/api/v1/bookings', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getMyBookings: () => apiFetch<BookingItem[]>('/api/v1/bookings/my'),

  getSuggestions: (bookingId: string) =>
    apiFetch<{ bookingId: string; suggestedSlot: SuggestedSlot | null }>(
      `/api/v1/bookings/${bookingId}/suggestions`
    ),

  rescheduleBooking: (
    bookingId: string,
    payload: { acceptSuggested?: boolean; appointmentDate?: string; slotPeriod?: string }
  ) =>
    apiFetch<BookingItem>(`/api/v1/bookings/${bookingId}/reschedule`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  cancelBooking: (bookingId: string) =>
    apiFetch<BookingItem>(`/api/v1/bookings/${bookingId}`, {
      method: 'DELETE',
    }),
};
