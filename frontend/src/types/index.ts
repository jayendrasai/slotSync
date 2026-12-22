export type UserRole = 'citizen' | 'officer' | 'admin';

export interface UserProfile {
  id: string;
  name: string;
  phone: string;
  isPhoneVerified: boolean;
  email?: string | null;
  age?: number | null;
  isDisabled: boolean;
  priorityTier: number;
  priorityReason: string;
  role: UserRole;
  createdAt: string;
}

export interface OfficerAttendance {
  date: string | null;
  status: 'available' | 'absent' | 'on_break' | null;
  checkInTime: string | null;
}

export interface OfficerProfile {
  id: string;
  employeeId: string;
  name: string;
  phone: string;
  departmentId: string;
  departmentName: string;
  locationId: string;
  locationName: string;
  counterNumber: number | null;
  serviceIds: string[];
  serviceNames?: string[];
  services?: Array<{
    id: string;
    serviceName: string;
    serviceCode: string;
    avgProcessingMinutes: number;
  }>;
  isApproved: boolean;
  role: 'officer';
  checkedInToday?: boolean;
  dailyAttendance: OfficerAttendance | null;
}

export interface AuthTokenResponse {
  accessToken: string;
  tokenType: string;
  expiresInMinutes: number;
  role: UserRole;
  user: UserProfile | OfficerProfile;
}

export interface DemoAccount {
  label: string;
  role: UserRole;
  identifier: string;
  password: string;
  hint: string;
}

export interface LocationItem {
  id: string;
  code: string;
  name: string;
  district: string;
  state: string;
}

export interface DepartmentItem {
  id: string;
  code: string;
  name: string;
  description: string;
  icon: string;
  serviceCount: number;
  activeOfficersCount: number;
  avgPredictedWaitMinutes: number;
}

export interface FormFieldSchema {
  name: string;
  label: string;
  type: 'text' | 'select';
  required: boolean;
  placeholder?: string;
  options?: string[];
}

export interface ServiceItem {
  id: string;
  departmentId: string;
  departmentName: string;
  departmentCode?: string;
  serviceName: string;
  serviceCode: string;
  description: string;
  locationId: string;
  locationName: string;
  requiredDocs: string[];
  formFields?: FormFieldSchema[];
  avgProcessingMinutes: number;
  slotCapacityPerOfficer: number;
  activeCountersCount?: number;
  mlAvgWaitMinutes?: number;
  isActive: boolean;
}

export interface SlotItem {
  slotPeriod: string;
  displayLabel: string;
  isLunchBreak: boolean;
  isPast: boolean;
  activeOfficersCount: number;
  maxCapacity: number;
  bookedCount: number;
  seatsLeft: number;
  predictedWaitMinutes: number;
  loadLevel: 'low' | 'moderate' | 'high' | 'full' | 'lunch' | 'past';
}

export interface DaySlots {
  date: string;
  dayLabel: string;
  isToday: boolean;
  slots: SlotItem[];
}

export interface ServiceSlotsResponse {
  serviceId: string;
  serviceName: string;
  serviceCode: string;
  departmentName: string;
  locationId: string;
  locationName: string;
  activeOfficersCount: number;
  avgProcessingMinutes: number;
  slotCapacityPerOfficer: number;
  days: DaySlots[];
}

export interface SuggestedSlot {
  date: string;
  slotPeriod: string;
  displayLabel: string;
  predictedWaitMinutes: number;
  costScore: number;
  seatsLeft: number;
  reason: string;
  suggestedAt: string;
}

export type BookingStatus =
  | 'confirmed'
  | 'in_progress'
  | 'completed'
  | 'no_show'
  | 'reschedule_required'
  | 'cancelled';

export interface BookingItem {
  id: string;
  tokenNumber: string;
  citizenId: string;
  applicantName: string;
  applicantPhone: string;
  applicantAge: number | null;
  applicantIsDisabled: boolean;
  serviceId: string;
  serviceName: string;
  serviceCode: string;
  departmentName: string;
  locationId: string;
  locationName: string;
  assignedOfficerId: string | null;
  assignedCounterNumber: number | null;
  appointmentDate: string;
  slotPeriod: string;
  slotDisplayLabel: string;
  queuePosition: number | null;
  peopleAhead: number;
  priorityTier: number;
  priorityReason: string;
  serviceFormData: Record<string, string | number | boolean>;
  status: BookingStatus;
  predictedWaitMinutes: number;
  actualWaitMinutes: number | null;
  suggestedSlot: SuggestedSlot | null;
  rescheduleReason: string | null;
  calledAt: string | null;
  completedAt: string | null;
  graceEndsAt: string | null;
  createdAt: string;
}

export interface OfficerQueueResponse {
  date: string;
  officerAttendance: OfficerAttendance | null;
  capacity: {
    activeOfficersCount: number;
    maxCapacity: number;
    bookedCount: number;
    seatsLeft: number;
  } | null;
  gracePeriodSeconds: number;
  allowGraceOverride: boolean;
  bookings: BookingItem[];
}

export interface MlMetrics {
  algorithm?: string;
  features?: string[];
  mae?: number;
  rmse?: number;
  r2?: number;
  syntheticSamples?: number;
  historicalSamples?: number;
  totalTrainingSamples?: number;
  testSamples?: number;
  featureImportances?: Record<string, number>;
  trainedAt?: string;
  trainDurationMs?: number;
}

export interface AdminAnalyticsResponse {
  summary: {
    totalBookings: number;
    activeBookings: number;
    completedBookings: number;
    noShowBookings: number;
    rescheduleRequiredBookings: number;
    cancelledBookings: number;
    avgPredictedWaitMinutes: number;
    avgActualWaitMinutes: number;
    activeOfficersCount: number;
    pendingOfficersCount: number;
  };
  statusBreakdown: Record<string, number>;
  byDepartment: Array<{
    departmentName: string;
    departmentCode: string;
    totalBookings: number;
    completedBookings: number;
    activeBookings: number;
    rescheduleRequired: number;
    avgPredictedWaitMinutes: number;
    avgActualWaitMinutes: number;
    activeOfficers: number;
    totalOfficers: number;
  }>;
  mlMetrics: MlMetrics;
}

export interface AuditLogItem {
  id: string;
  actorId: string;
  actorRole: string;
  action: string;
  resourceType: string;
  resourceId: string;
  metadata: Record<string, unknown>;
  requestId: string;
  ipAddress: string | null;
  timestamp: string;
}

export interface WsEventMessage {
  event: string;
  payload: Record<string, unknown>;
}
