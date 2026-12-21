import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { Router, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { JobsApi } from '../../../core/api/jobs.api';
import { JobDto, JobHistoryEntry, JobStatus, Priority, ReportDto } from '../../../core/api/models';
import { ReportsApi } from '../../../core/api/reports.api';
import { UsersApi } from '../../../core/api/users.api';
import { ConfirmDialogService } from '../../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';
import { AssignDialogService } from './assign-dialog/assign-dialog';
import { JobDetail } from './job-detail';

const ASSIGNED_JOB: JobDto = {
  id: 42,
  title: 'Pump check',
  description: 'Check pressure',
  site: {
    id: 3,
    customerId: 2,
    name: 'Ferozepur Rd',
    address: 'Lahore',
    latitude: 0,
    longitude: 0,
    customer: { id: 2, name: 'Nishat Mills', contactName: 'Ahmed Raza', phone: '', email: '' },
  },
  jobDate: '2026-12-14',
  windowStart: '09:00:00',
  windowEnd: '10:00:00',
  priority: Priority.High,
  assignedTo: { id: 7, fullName: 'Usman Ali' },
  status: JobStatus.Assigned,
  failureReason: null,
  isOverdue: false,
  version: 3,
};

const COMPLETED_JOB: JobDto = { ...ASSIGNED_JOB, status: JobStatus.Completed };
const CREATED_JOB: JobDto = { ...ASSIGNED_JOB, assignedTo: null, status: JobStatus.Created };

const HISTORY_FULL: JobHistoryEntry[] = [
  {
    oldStatus: null,
    newStatus: JobStatus.Created,
    changedBy: 'Bilal',
    changedAt: '2026-12-12T16:32:00',
    note: null,
  },
  {
    oldStatus: JobStatus.Created,
    newStatus: JobStatus.Assigned,
    changedBy: 'Bilal',
    changedAt: '2026-12-12T16:40:00',
    note: 'to Usman',
  },
  {
    oldStatus: JobStatus.Assigned,
    newStatus: JobStatus.Started,
    changedBy: 'Usman',
    changedAt: '2026-12-15T09:10:00',
    note: null,
  },
  {
    oldStatus: JobStatus.Started,
    newStatus: JobStatus.Completed,
    changedBy: 'Usman',
    changedAt: '2026-12-15T10:02:00',
    note: 'Report submitted',
  },
];

const REPORT: ReportDto = {
  notes: 'Replaced filter.',
  photos: [{ id: 1, url: '/f/1' }],
  signatureUrl: '/f/sig',
  submittedAt: '2026-12-15T10:02:00',
};

function setup(
  opts: {
    job?: JobDto;
    history?: JobHistoryEntry[];
    report?: ReportDto;
    reportError?: boolean;
    jobError?: boolean;
  } = {},
) {
  const jobs = {
    list: vi.fn(),
    getSchedule: vi.fn(),
    getMine: vi.fn(),
    getById: vi
      .fn()
      .mockReturnValue(
        opts.jobError
          ? throwError(() => new HttpErrorResponse({ status: 404 }))
          : of(opts.job ?? ASSIGNED_JOB),
      ),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn().mockReturnValue(of(void 0)),
    getHistory: vi.fn().mockReturnValue(of(opts.history ?? HISTORY_FULL)),
    assign: vi
      .fn()
      .mockReturnValue(of({ id: 42, status: JobStatus.Assigned, failureReason: null })),
    unassign: vi
      .fn()
      .mockReturnValue(of({ id: 42, status: JobStatus.Created, failureReason: null })),
    start: vi.fn(),
    complete: vi.fn(),
    fail: vi.fn(),
  };
  const reports = {
    submit: vi.fn(),
    getForJob: vi
      .fn()
      .mockReturnValue(
        opts.reportError
          ? throwError(() => new HttpErrorResponse({ status: 404 }))
          : of(opts.report ?? REPORT),
      ),
  };
  const users = {
    list: vi.fn().mockReturnValue(
      of({
        items: [
          { id: 7, fullName: 'Usman Ali', email: 'u@x', role: 'FieldStaff', isActive: true },
          { id: 8, fullName: 'Hira Khan', email: 'h@x', role: 'FieldStaff', isActive: true },
        ],
        page: 1,
        pageSize: 100,
        totalCount: 2,
      }),
    ),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    deactivate: vi.fn(),
    resetPassword: vi.fn(),
  };
  const snack = { success: vi.fn(), error: vi.fn(), undoable: vi.fn() };
  const confirm = { ask: vi.fn().mockResolvedValue(true) };
  const assign = { pick: vi.fn().mockResolvedValue(8) };
  const matDialog = { open: vi.fn() };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: JobsApi, useValue: jobs },
      { provide: ReportsApi, useValue: reports },
      { provide: UsersApi, useValue: users },
      { provide: SnackbarService, useValue: snack },
      { provide: ConfirmDialogService, useValue: confirm },
      { provide: AssignDialogService, useValue: assign },
      { provide: MatDialog, useValue: matDialog },
    ],
  });
  const fixture = TestBed.createComponent(JobDetail);
  fixture.componentRef.setInput('jobId', '42');
  fixture.detectChanges();
  return {
    fixture,
    jobs,
    reports,
    users,
    snack,
    confirm,
    assign,
    matDialog,
    router: TestBed.inject(Router),
  };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  // Drain two rounds of microtasks — load() has Promise.all + report await nested.
  await fixture.whenStable();
  await fixture.whenStable();
  fixture.detectChanges();
}

interface Harness {
  state: () => string;
  job: () => JobDto | null;
  report: () => ReportDto | null;
  took: () => { minutes: number } | null;
  canEdit: () => boolean;
  canDelete: () => boolean;
  canAssign: () => boolean;
  canReassign: () => boolean;
  onDelete: () => Promise<void>;
  onAssign: (mode: 'assign' | 'reassign') => Promise<void>;
  onUnassign: () => Promise<void>;
  openPhoto: (i: number) => Promise<void>;
}

describe('JobDetail', () => {
  it('loads the job, history and report in parallel on a Completed job', async () => {
    const { fixture, jobs, reports } = setup({ job: COMPLETED_JOB });
    await settle(fixture);
    expect(jobs.getById).toHaveBeenCalledWith(42);
    expect(jobs.getHistory).toHaveBeenCalledWith(42);
    expect(reports.getForJob).toHaveBeenCalledWith(42);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.state()).toBe('ready');
    expect(comp.took()?.minutes).toBe(52);
    expect(comp.report()).not.toBeNull();
  });

  it('skips the report fetch on an Assigned job', async () => {
    const { fixture, reports } = setup();
    await settle(fixture);
    expect(reports.getForJob).not.toHaveBeenCalled();
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.report()).toBeNull();
  });

  it('surfaces the action row only on editable statuses', async () => {
    const { fixture } = setup({ job: COMPLETED_JOB });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.canEdit()).toBe(false);
    expect(comp.canAssign()).toBe(false);
    expect(comp.canDelete()).toBe(false);
  });

  it('allows Assign + Delete on a Created job', async () => {
    const { fixture } = setup({ job: CREATED_JOB });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.canAssign()).toBe(true);
    expect(comp.canDelete()).toBe(true);
    expect(comp.canReassign()).toBe(false);
  });

  it('allows Reassign but not Delete on an Assigned job', async () => {
    const { fixture } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.canReassign()).toBe(true);
    expect(comp.canDelete()).toBe(false);
  });

  it('delete confirms and navigates back to the jobs list on success', async () => {
    const { fixture, jobs, snack, confirm, router } = setup({ job: CREATED_JOB });
    await settle(fixture);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.onDelete();
    expect(confirm.ask).toHaveBeenCalled();
    expect(jobs.remove).toHaveBeenCalledWith(42);
    expect(snack.success).toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith(['/jobs']);
  });

  it('assign picks staff and calls assign with the current version', async () => {
    const { fixture, jobs, assign } = setup({ job: CREATED_JOB });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.onAssign('assign');
    expect(assign.pick).toHaveBeenCalled();
    expect(jobs.assign).toHaveBeenCalledWith(42, { staffId: 8, version: 3 });
  });

  it('unassign confirms and calls unassign with the current version', async () => {
    const { fixture, jobs, confirm } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.onUnassign();
    expect(confirm.ask).toHaveBeenCalled();
    expect(jobs.unassign).toHaveBeenCalledWith(42, { version: 3 });
  });

  it('opens the photo viewer dialog at the picked index', async () => {
    const { fixture, matDialog } = setup({ job: COMPLETED_JOB });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.openPhoto(0);
    expect(matDialog.open).toHaveBeenCalled();
    const call = matDialog.open.mock.calls[0];
    expect(call[1].data.startIndex).toBe(0);
    expect(call[1].data.photos).toHaveLength(1);
  });

  it('shows the error state when the job fails to load', async () => {
    const { fixture } = setup({ jobError: true });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.state()).toBe('error');
    expect(comp.job()).toBeNull();
  });
});
