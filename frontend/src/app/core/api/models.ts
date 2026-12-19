/**
 * API contract shapes — see docs/api-contract.md.
 *
 * Every mock and every real HttpClient service returns these types; a screen
 * depends only on the shapes here, so swapping mock for real changes one
 * provider line and no component code.
 */

export type Role = 'Admin' | 'Planner' | 'FieldStaff';

export const JobStatus = {
  Created: 'Created',
  Assigned: 'Assigned',
  Started: 'Started',
  Completed: 'Completed',
  Failed: 'Failed',
} as const;
export type JobStatus = (typeof JobStatus)[keyof typeof JobStatus];

export const Priority = {
  Low: 'Low',
  Medium: 'Medium',
  High: 'High',
} as const;
export type Priority = (typeof Priority)[keyof typeof Priority];

export interface UserDto {
  id: number;
  fullName: string;
  email: string;
  role: Role;
  isActive: boolean;
}

export interface UserRef {
  id: number;
  fullName: string;
}

export interface CustomerDto {
  id: number;
  name: string;
  contactName: string;
  phone: string;
  email: string;
  sites?: SiteDto[];
}

export interface SiteDto {
  id: number;
  customerId: number;
  name: string;
  address: string;
  latitude: number;
  longitude: number;
}

export interface SiteWithCustomerDto extends SiteDto {
  customer: Omit<CustomerDto, 'sites'>;
}

export interface JobDto {
  id: number;
  title: string;
  description: string;
  site: SiteWithCustomerDto;
  jobDate: string;
  windowStart: string;
  windowEnd: string;
  priority: Priority;
  assignedTo: UserRef | null;
  status: JobStatus;
  failureReason: string | null;
  isOverdue: boolean;
  version: number;
}

export interface JobCreate {
  title: string;
  description: string;
  siteId: number;
  jobDate: string;
  windowStart: string;
  windowEnd: string;
  priority: Priority;
  assignedTo?: number | null;
}

export interface JobUpdate extends JobCreate {
  version: number;
}

export interface JobStatusResult {
  id: number;
  status: JobStatus;
  failureReason: string | null;
}

export interface JobHistoryEntry {
  oldStatus: JobStatus | null;
  newStatus: JobStatus;
  changedBy: string;
  changedAt: string;
  note: string | null;
}

export interface ScheduleStaffRow {
  user: UserRef;
  jobs: JobDto[];
}

export interface ScheduleDto {
  unassigned: JobDto[];
  staff: ScheduleStaffRow[];
}

export interface ReportPhotoDto {
  id: number;
  url: string;
}

export interface ReportDto {
  notes: string;
  photos: ReportPhotoDto[];
  signatureUrl: string;
  submittedAt: string;
}

export interface DutyStatusDto {
  onDuty: boolean;
  startedAt: string | null;
}

export interface LocationPing {
  latitude: number;
  longitude: number;
  accuracy?: number;
  recordedAt: string;
}

export interface CurrentLocationDto {
  user: UserRef;
  latitude: number;
  longitude: number;
  recordedAt: string;
  currentJob: { id: number; title: string } | null;
}

export interface DashboardSummaryDto {
  completedToday: number;
  inProgress: number;
  overdue: number;
  unassigned: number;
}

export interface DashboardAttentionDto {
  overdue: JobDto[];
  unassigned: JobDto[];
}
