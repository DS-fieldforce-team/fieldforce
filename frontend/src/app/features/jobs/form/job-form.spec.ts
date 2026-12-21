import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { JobsApi } from '../../../core/api/jobs.api';
import { JobDto, JobStatus, Priority, SiteDto, UserDto } from '../../../core/api/models';
import { SitesApi } from '../../../core/api/sites.api';
import { UsersApi } from '../../../core/api/users.api';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';
import { JobForm } from './job-form';

const SITES: SiteDto[] = [
  { id: 3, customerId: 2, name: 'Ferozepur Rd', address: 'Lahore', latitude: 0, longitude: 0 },
];
const STAFF: UserDto[] = [
  { id: 7, fullName: 'Usman Ali', email: 'u@x', role: 'FieldStaff', isActive: true },
  { id: 8, fullName: 'Hira Khan', email: 'h@x', role: 'FieldStaff', isActive: true },
];

const EXISTING: JobDto = {
  id: 42,
  title: 'Pump check',
  description: 'Check pressure',
  site: {
    ...SITES[0],
    customer: { id: 2, name: 'Nishat Mills', contactName: '', phone: '', email: '' },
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

function setup(
  opts: {
    jobId?: number;
    create?: ReturnType<typeof vi.fn>;
    update?: ReturnType<typeof vi.fn>;
    getById?: ReturnType<typeof vi.fn>;
    list?: ReturnType<typeof vi.fn>;
  } = {},
) {
  const jobs = {
    list:
      opts.list ?? vi.fn().mockReturnValue(of({ items: [], page: 1, pageSize: 1, totalCount: 0 })),
    getSchedule: vi.fn(),
    getMine: vi.fn(),
    getById: opts.getById ?? vi.fn().mockReturnValue(of(EXISTING)),
    create: opts.create ?? vi.fn().mockReturnValue(of({ ...EXISTING, id: 99 })),
    update: opts.update ?? vi.fn().mockReturnValue(of({ ...EXISTING, version: 4 })),
    remove: vi.fn(),
    getHistory: vi.fn(),
    assign: vi.fn(),
    unassign: vi.fn(),
    start: vi.fn(),
    complete: vi.fn(),
    fail: vi.fn(),
  };
  const sites = {
    list: vi.fn().mockReturnValue(of({ items: SITES, page: 1, pageSize: 100, totalCount: 1 })),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
  };
  const users = {
    list: vi.fn().mockReturnValue(of({ items: STAFF, page: 1, pageSize: 100, totalCount: 2 })),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    deactivate: vi.fn(),
    resetPassword: vi.fn(),
  };
  const snack = { success: vi.fn(), error: vi.fn(), undoable: vi.fn() };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: JobsApi, useValue: jobs },
      { provide: SitesApi, useValue: sites },
      { provide: UsersApi, useValue: users },
      { provide: SnackbarService, useValue: snack },
    ],
  });
  const fixture = TestBed.createComponent(JobForm);
  if (opts.jobId !== undefined) fixture.componentRef.setInput('jobId', opts.jobId);
  fixture.detectChanges();
  return { fixture, jobs, sites, users, snack, router: TestBed.inject(Router) };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  await fixture.whenStable();
  fixture.detectChanges();
}

interface Harness {
  form: {
    setValue: (v: unknown) => void;
    patchValue: (v: unknown) => void;
    controls: Record<string, { value: unknown; errors: Record<string, unknown> | null }>;
    errors: Record<string, unknown> | null;
    invalid: boolean;
    valid: boolean;
  };
  submit: () => Promise<void>;
  conflict: () => unknown;
  keepEditing: () => void;
  reloadLatest: () => Promise<void>;
  windowError: () => boolean;
}

const VALID = {
  title: 'Boiler service',
  description: '',
  siteId: 3,
  priority: Priority.Medium,
  jobDate: '2026-12-14',
  windowStart: '09:00',
  windowEnd: '10:00',
  assignedTo: null,
};

describe('JobForm', () => {
  it('starts blank in create mode and refuses an empty submit', async () => {
    const { fixture, jobs } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.submit();
    expect(jobs.create).not.toHaveBeenCalled();
    expect(comp.form.invalid).toBe(true);
  });

  it('calls create with a full JobCreate payload on valid submit', async () => {
    const { fixture, jobs, snack } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue(VALID);
    await comp.submit();
    expect(jobs.create).toHaveBeenCalledWith({
      title: 'Boiler service',
      description: '',
      siteId: 3,
      jobDate: '2026-12-14',
      windowStart: '09:00:00',
      windowEnd: '10:00:00',
      priority: Priority.Medium,
      assignedTo: null,
    });
    expect(snack.success).toHaveBeenCalled();
  });

  it('loads the job and calls update with version in edit mode', async () => {
    const { fixture, jobs } = setup({ jobId: 42 });
    await settle(fixture);
    expect(jobs.getById).toHaveBeenCalledWith(42);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.form.controls['title'].value).toBe('Pump check');
    await comp.submit();
    expect(jobs.update).toHaveBeenCalledWith(
      42,
      expect.objectContaining({
        version: 3,
        siteId: 3,
        windowStart: '09:00:00',
      }),
    );
  });

  it('flags the end-before-start case and blocks save', async () => {
    const { fixture, jobs } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({ ...VALID, windowEnd: '08:30' });
    await comp.submit();
    expect(comp.windowError()).toBe(true);
    expect(jobs.create).not.toHaveBeenCalled();
  });

  it('maps a 400 ProblemDetails onto the form controls', async () => {
    const error = new HttpErrorResponse({
      status: 400,
      error: { errors: { title: ['Already in use.'] } },
    });
    const create = vi.fn().mockReturnValue(throwError(() => error));
    const { fixture } = setup({ create });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue(VALID);
    await comp.submit();
    expect(comp.form.controls['title'].errors?.['server']).toBe('Already in use.');
  });

  it('shows the conflict banner on 409 CONCURRENT_MODIFICATION', async () => {
    const changedAt = new Date().toISOString();
    const error = new HttpErrorResponse({
      status: 409,
      error: {
        code: 'CONCURRENT_MODIFICATION',
        detail: 'stale',
        current: {
          assignedTo: { id: 8, fullName: 'Hira Khan' },
          lastChange: { changedBy: 'Sara', changedAt, note: 'reassigned' },
        },
      },
    });
    const update = vi.fn().mockReturnValue(throwError(() => error));
    const { fixture } = setup({ jobId: 42, update });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.submit();
    const conflict = comp.conflict() as {
      actor: string | null;
      action: string | null;
      at: string | null;
    };
    expect(conflict).not.toBeNull();
    expect(conflict.actor).toBe('Sara');
    expect(conflict.action).toContain('Hira Khan');
    expect(conflict.at).toBe(changedAt);
  });

  it('Keep editing hides the banner without touching the form', async () => {
    const error = new HttpErrorResponse({
      status: 409,
      error: { code: 'CONCURRENT_MODIFICATION', current: { lastChange: null, assignedTo: null } },
    });
    const update = vi.fn().mockReturnValue(throwError(() => error));
    const { fixture } = setup({ jobId: 42, update });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.submit();
    expect(comp.conflict()).not.toBeNull();
    comp.keepEditing();
    expect(comp.conflict()).toBeNull();
  });

  it('Reload latest refetches the job and clears the banner', async () => {
    const error = new HttpErrorResponse({
      status: 409,
      error: { code: 'CONCURRENT_MODIFICATION', current: { lastChange: null, assignedTo: null } },
    });
    const update = vi.fn().mockReturnValue(throwError(() => error));
    const fresher = { ...EXISTING, version: 9, title: 'Pump check v2' };
    const getById = vi.fn().mockReturnValueOnce(of(EXISTING)).mockReturnValueOnce(of(fresher));
    const { fixture, jobs } = setup({ jobId: 42, update, getById });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.submit();
    expect(comp.conflict()).not.toBeNull();
    await comp.reloadLatest();
    expect(jobs.getById).toHaveBeenCalledTimes(2);
    expect(comp.conflict()).toBeNull();
    expect(comp.form.controls['title'].value).toBe('Pump check v2');
  });
});
