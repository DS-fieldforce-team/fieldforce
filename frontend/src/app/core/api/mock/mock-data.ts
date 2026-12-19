/**
 * Seed data for the mock API services — shaped like docs/api-contract.md.
 *
 * The frontend builds against these fixtures until each real backend route
 * lands. Stay small and consistent: a job's site, and that site's customer,
 * must exist in the arrays below.
 */

import {
  CurrentLocationDto,
  CustomerDto,
  DutyStatusDto,
  JobDto,
  JobHistoryEntry,
  JobStatus,
  Priority,
  ReportDto,
  SiteDto,
  SiteWithCustomerDto,
  UserDto,
} from '../models';

export interface SeedData {
  users: UserDto[];
  customers: CustomerDto[];
  sites: SiteDto[];
  jobs: JobDto[];
  history: Map<number, JobHistoryEntry[]>;
  reports: Map<number, ReportDto>;
  duty: Map<number, DutyStatusDto>;
  locations: CurrentLocationDto[];
}

const USERS: UserDto[] = [
  {
    id: 1,
    fullName: 'Ayesha Admin',
    email: 'admin@fieldforce.test',
    role: 'Admin',
    isActive: true,
  },
  {
    id: 2,
    fullName: 'Sana Planner',
    email: 'planner@fieldforce.test',
    role: 'Planner',
    isActive: true,
  },
  {
    id: 3,
    fullName: 'Usman Field',
    email: 'usman@fieldforce.test',
    role: 'FieldStaff',
    isActive: true,
  },
  {
    id: 4,
    fullName: 'Bilal Field',
    email: 'bilal@fieldforce.test',
    role: 'FieldStaff',
    isActive: true,
  },
  {
    id: 5,
    fullName: 'Hina Field',
    email: 'hina@fieldforce.test',
    role: 'FieldStaff',
    isActive: false,
  },
];

const CUSTOMERS: CustomerDto[] = [
  {
    id: 1,
    name: 'Nishat Mills',
    contactName: 'Ahmed Raza',
    phone: '+92-300-1111111',
    email: 'ops@nishat.test',
  },
  {
    id: 2,
    name: 'Packages Ltd',
    contactName: 'Zara Khan',
    phone: '+92-300-2222222',
    email: 'ops@packages.test',
  },
];

const SITES: SiteDto[] = [
  {
    id: 1,
    customerId: 1,
    name: 'Nishat Lahore',
    address: '7-KM Raiwind Road, Lahore',
    latitude: 31.4091,
    longitude: 74.231,
  },
  {
    id: 2,
    customerId: 1,
    name: 'Nishat Faisalabad',
    address: 'Sheikhupura Road, Faisalabad',
    latitude: 31.4504,
    longitude: 73.135,
  },
  {
    id: 3,
    customerId: 2,
    name: 'Packages Lahore',
    address: 'Shahrah-e-Roomi, Lahore',
    latitude: 31.5204,
    longitude: 74.3587,
  },
];

function siteWithCustomer(siteId: number): SiteWithCustomerDto {
  const site = SITES.find((s) => s.id === siteId);
  if (!site) throw new Error(`seed site ${siteId} missing`);
  const customer = CUSTOMERS.find((c) => c.id === site.customerId);
  if (!customer) throw new Error(`seed customer ${site.customerId} missing`);
  // The nested customer in the contract has no further nesting (no sites[]).
  return {
    ...site,
    customer: {
      id: customer.id,
      name: customer.name,
      contactName: customer.contactName,
      phone: customer.phone,
      email: customer.email,
    },
  };
}

function makeJob(partial: Omit<JobDto, 'site' | 'isOverdue'> & { siteId: number }): JobDto {
  const { siteId, ...rest } = partial;
  return { ...rest, site: siteWithCustomer(siteId), isOverdue: false };
}

const TODAY = '2026-12-19';
const YESTERDAY = '2026-12-18';
const TOMORROW = '2026-12-20';

const JOBS: JobDto[] = [
  makeJob({
    id: 1,
    title: 'Pump check',
    description: 'Monthly inspection of pump A',
    siteId: 1,
    jobDate: TODAY,
    windowStart: '09:00',
    windowEnd: '10:00',
    priority: Priority.High,
    assignedTo: { id: 3, fullName: 'Usman Field' },
    status: JobStatus.Started,
    failureReason: null,
    version: 2,
  }),
  makeJob({
    id: 2,
    title: 'Filter replacement',
    description: 'Replace filter in line 2',
    siteId: 2,
    jobDate: TODAY,
    windowStart: '11:00',
    windowEnd: '12:30',
    priority: Priority.Medium,
    assignedTo: { id: 4, fullName: 'Bilal Field' },
    status: JobStatus.Assigned,
    failureReason: null,
    version: 1,
  }),
  makeJob({
    id: 3,
    title: 'Safety audit',
    description: 'Quarterly safety walkthrough',
    siteId: 3,
    jobDate: TODAY,
    windowStart: '14:00',
    windowEnd: '16:00',
    priority: Priority.High,
    assignedTo: null,
    status: JobStatus.Created,
    failureReason: null,
    version: 1,
  }),
  makeJob({
    id: 4,
    title: 'Belt alignment',
    description: 'Realign conveyor belt C',
    siteId: 1,
    jobDate: YESTERDAY,
    windowStart: '09:00',
    windowEnd: '11:00',
    priority: Priority.Medium,
    assignedTo: { id: 3, fullName: 'Usman Field' },
    status: JobStatus.Completed,
    failureReason: null,
    version: 3,
  }),
  makeJob({
    id: 5,
    title: 'Lubrication',
    description: 'Lubricate bearings on gearbox',
    siteId: 2,
    jobDate: YESTERDAY,
    windowStart: '13:00',
    windowEnd: '14:00',
    priority: Priority.Low,
    assignedTo: { id: 4, fullName: 'Bilal Field' },
    status: JobStatus.Failed,
    failureReason: 'Part out of stock on site',
    version: 2,
  }),
  makeJob({
    id: 6,
    title: 'Noise investigation',
    description: 'Investigate vibration on motor B',
    siteId: 3,
    jobDate: TOMORROW,
    windowStart: '10:00',
    windowEnd: '12:00',
    priority: Priority.Medium,
    assignedTo: { id: 3, fullName: 'Usman Field' },
    status: JobStatus.Assigned,
    failureReason: null,
    version: 1,
  }),
  makeJob({
    id: 7,
    title: 'Panel inspection',
    description: 'Inspect electrical panel',
    siteId: 1,
    jobDate: TOMORROW,
    windowStart: '09:00',
    windowEnd: '10:00',
    priority: Priority.Low,
    assignedTo: null,
    status: JobStatus.Created,
    failureReason: null,
    version: 1,
  }),
];

const HISTORY = new Map<number, JobHistoryEntry[]>([
  [
    1,
    [
      {
        oldStatus: null,
        newStatus: JobStatus.Created,
        changedBy: 'Sana Planner',
        changedAt: `${TODAY}T07:00:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Created,
        newStatus: JobStatus.Assigned,
        changedBy: 'Sana Planner',
        changedAt: `${TODAY}T07:30:00Z`,
        note: 'Assigned to Usman',
      },
      {
        oldStatus: JobStatus.Assigned,
        newStatus: JobStatus.Started,
        changedBy: 'Usman Field',
        changedAt: `${TODAY}T09:05:00Z`,
        note: null,
      },
    ],
  ],
  [
    4,
    [
      {
        oldStatus: null,
        newStatus: JobStatus.Created,
        changedBy: 'Sana Planner',
        changedAt: `${YESTERDAY}T07:00:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Created,
        newStatus: JobStatus.Assigned,
        changedBy: 'Sana Planner',
        changedAt: `${YESTERDAY}T07:30:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Assigned,
        newStatus: JobStatus.Started,
        changedBy: 'Usman Field',
        changedAt: `${YESTERDAY}T09:10:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Started,
        newStatus: JobStatus.Completed,
        changedBy: 'Usman Field',
        changedAt: `${YESTERDAY}T10:45:00Z`,
        note: null,
      },
    ],
  ],
  [
    5,
    [
      {
        oldStatus: null,
        newStatus: JobStatus.Created,
        changedBy: 'Sana Planner',
        changedAt: `${YESTERDAY}T08:00:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Created,
        newStatus: JobStatus.Assigned,
        changedBy: 'Sana Planner',
        changedAt: `${YESTERDAY}T08:15:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Assigned,
        newStatus: JobStatus.Started,
        changedBy: 'Bilal Field',
        changedAt: `${YESTERDAY}T13:02:00Z`,
        note: null,
      },
      {
        oldStatus: JobStatus.Started,
        newStatus: JobStatus.Failed,
        changedBy: 'Bilal Field',
        changedAt: `${YESTERDAY}T13:40:00Z`,
        note: 'Part out of stock on site',
      },
    ],
  ],
]);

const REPORTS = new Map<number, ReportDto>([
  [
    4,
    {
      notes: 'Realigned and tested — within tolerance.',
      photos: [
        { id: 101, url: '/api/files/101' },
        { id: 102, url: '/api/files/102' },
      ],
      signatureUrl: '/api/files/103',
      submittedAt: `${YESTERDAY}T10:45:00Z`,
    },
  ],
]);

const LOCATIONS: CurrentLocationDto[] = [
  {
    user: { id: 3, fullName: 'Usman Field' },
    latitude: 31.4091,
    longitude: 74.231,
    recordedAt: `${TODAY}T09:20:00Z`,
    currentJob: { id: 1, title: 'Pump check' },
  },
  {
    user: { id: 4, fullName: 'Bilal Field' },
    latitude: 31.4504,
    longitude: 73.135,
    recordedAt: `${TODAY}T09:18:00Z`,
    currentJob: null,
  },
];

const DUTY = new Map<number, DutyStatusDto>([
  [3, { onDuty: true, startedAt: `${TODAY}T08:50:00Z` }],
  [4, { onDuty: true, startedAt: `${TODAY}T08:55:00Z` }],
]);

/** Deep-cloned seed, so every mock service starts from the same fresh state. */
export function buildSeed(): SeedData {
  return {
    users: USERS.map((u) => ({ ...u })),
    customers: CUSTOMERS.map((c) => ({ ...c })),
    sites: SITES.map((s) => ({ ...s })),
    jobs: JOBS.map((j) => ({
      ...j,
      site: { ...j.site, customer: { ...j.site.customer } },
      assignedTo: j.assignedTo ? { ...j.assignedTo } : null,
    })),
    history: new Map([...HISTORY].map(([k, v]) => [k, v.map((h) => ({ ...h }))])),
    reports: new Map(
      [...REPORTS].map(([k, v]) => [k, { ...v, photos: v.photos.map((p) => ({ ...p })) }]),
    ),
    duty: new Map([...DUTY].map(([k, v]) => [k, { ...v }])),
    locations: LOCATIONS.map((l) => ({
      ...l,
      user: { ...l.user },
      currentJob: l.currentJob ? { ...l.currentJob } : null,
    })),
  };
}
