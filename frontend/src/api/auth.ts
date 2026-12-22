import { apiFetch } from './client';
import type { AuthTokenResponse, DemoAccount, UserProfile } from '../types';

export const authApi = {
  sendOtp: (phone: string, purpose: 'citizen_register' | 'officer_register' | 'phone_change') =>
    apiFetch<{ message: string; phone: string; expiresInSeconds: number; devOtp?: string | null }>(
      '/api/v1/auth/otp/send',
      { method: 'POST', body: JSON.stringify({ phone, purpose }), skipAuth: purpose !== 'phone_change' }
    ),

  verifyOtp: (phone: string, otp: string, purpose: 'citizen_register' | 'officer_register' | 'phone_change') =>
    apiFetch<{ verified: boolean; phone: string; verificationToken: string }>('/api/v1/auth/otp/verify', {
      method: 'POST',
      body: JSON.stringify({ phone, otp, purpose }),
      skipAuth: purpose !== 'phone_change',
    }),

  registerCitizen: (payload: {
    name: string;
    phone: string;
    otpVerificationToken: string;
    email?: string;
    password: string;
    confirmPassword: string;
    age?: number | null;
    isDisabled?: boolean;
  }) =>
    apiFetch<AuthTokenResponse>('/api/v1/auth/citizen/register', {
      method: 'POST',
      body: JSON.stringify(payload),
      skipAuth: true,
    }),

  loginCitizen: (phone: string, password: string) =>
    apiFetch<AuthTokenResponse>('/api/v1/auth/citizen/login', {
      method: 'POST',
      body: JSON.stringify({ phone, password }),
      skipAuth: true,
    }),

  registerOfficer: (payload: {
    employeeId: string;
    name: string;
    phone: string;
    otpVerificationToken: string;
    departmentId: string;
    serviceIds: string[];
    locationId: string;
    counterNumber?: number;
    password: string;
    confirmPassword: string;
  }) =>
    apiFetch<{ message: string }>('/api/v1/auth/officer/register', {
      method: 'POST',
      body: JSON.stringify(payload),
      skipAuth: true,
    }),

  loginOfficer: (employeeId: string, password: string) =>
    apiFetch<AuthTokenResponse>('/api/v1/auth/officer/login', {
      method: 'POST',
      body: JSON.stringify({ employeeId, password }),
      skipAuth: true,
    }),

  loginAdmin: (identifier: string, password: string) =>
    apiFetch<AuthTokenResponse>('/api/v1/auth/admin/login', {
      method: 'POST',
      body: JSON.stringify({ identifier, password }),
      skipAuth: true,
    }),

  getDemoAccounts: () =>
    apiFetch<{ enabled: boolean; accounts: DemoAccount[] }>('/api/v1/auth/demo-accounts', {
      skipAuth: true,
    }),

  getMyProfile: () => apiFetch<UserProfile>('/api/v1/users/me'),

  updateMyProfile: (payload: Record<string, unknown>) =>
    apiFetch<UserProfile>('/api/v1/users/me', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
};
