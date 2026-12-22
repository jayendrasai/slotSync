import { apiFetch } from './client';
import type {
  AdminAnalyticsResponse,
  AuditLogItem,
  MlMetrics,
  OfficerProfile,
  ServiceItem,
} from '../types';

export const adminApi = {
  getOfficers: () => apiFetch<OfficerProfile[]>('/api/v1/admin/officers'),

  approveOfficer: (officerId: string, isApproved: boolean, counterNumber?: number, note?: string) =>
    apiFetch<OfficerProfile & { rescheduleSummary?: Record<string, unknown> }>(
      `/api/v1/admin/officers/${officerId}/approve`,
      {
        method: 'PATCH',
        body: JSON.stringify({ isApproved, counterNumber, note }),
      }
    ),

  getAnalytics: () => apiFetch<AdminAnalyticsResponse>('/api/v1/admin/analytics'),

  getServices: () => apiFetch<ServiceItem[]>('/api/v1/admin/services'),

  createService: (payload: {
    departmentId: string;
    locationId: string;
    serviceName: string;
    serviceCode: string;
    description: string;
    requiredDocs: string[];
    avgProcessingMinutes: number;
    slotCapacityPerOfficer: number;
  }) =>
    apiFetch<ServiceItem>('/api/v1/admin/services', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateService: (serviceId: string, payload: Record<string, unknown>) =>
    apiFetch<ServiceItem>(`/api/v1/admin/services/${serviceId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getMlMetrics: () => apiFetch<MlMetrics>('/api/v1/admin/ml/metrics'),

  retrainMl: () => apiFetch<MlMetrics>('/api/v1/admin/ml/retrain', { method: 'POST' }),

  getAuditLogs: (limit = 100) => apiFetch<AuditLogItem[]>(`/api/v1/admin/audit-logs?limit=${limit}`),
};
