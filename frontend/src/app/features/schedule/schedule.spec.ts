import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { JobsApi } from '../../core/api/jobs.api';
import { JobDto, JobStatus, Priority, ScheduleDto, UserRef } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';
import { SnackbarService } from '../../shared/snackbar/snackbar.service';
import { AssignDialogService } from '../jobs/detail/assign-dialog/assign-dialog';
import { Schedule } from './schedule';
import { todayIso } from './schedule.helpers';

function job(partial: Partial<JobDto> & { id: number; assignedTo?: UserRef | null }): JobDto {
  return {
    title: `Job ${partial.id}`,
    description: '',
    site: {
      id: 1,
      customerId: 1,
      name: 'Site',
      address: '',
      latitude: 0,
      longitude: 0,
      customer: { id: 1, name: 'Nishat Mills', contactName: '', phone: '', email: '' },
    },
    jobDate: '2026-12-15',
    windowStart: '09:00:00',
    windowEnd: '10:00:00',
    priority: Priority.Medium,
    assignedTo: null,
    status: JobStatus.Assigned,
    failureReason: null,
    isOverdue: false,
    version: 1,
    ...partial,
  };
}

function schedule(
  unassigned: JobDto[],
  staffJobs: { user: UserRef; jobs: JobDto[] }[],
): ScheduleDto {
  return { unassigned, staff: staffJobs };
}

function setup(
  opts: {
    schedule?: ScheduleDto;
    scheduleError?: boolean;
    assignResult?: number | null;
    queryParams?: Record<string, string>;
  } = {},
) {
  const queryParamMap = new BehaviorSubject(convertToParamMap(opts.queryParams ?? {}));
  const jobs = {
    list: vi.fn(),
    getSchedule: vi
      .fn()
      .mockReturnValue(
        opts.scheduleError
          ? throwError(() => new HttpErrorResponse({ status: 500 }))
          : of(opts.schedule ?? schedule([], [])),
      ),
    getMine: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    getHistory: vi.fn(),
    assign: vi.fn().mockReturnValue(of({ id: 1, status: JobStatus.Assigned, failureReason: null })),
    unassign: vi.fn(),
    start: vi.fn(),
    complete: vi.fn(),
    fail: vi.fn(),
  };
  const users = {
    list: vi.fn().mockReturnValue(
      of({
        items: [{ id: 7, fullName: 'Usman Ali', email: 'u@x', role: 'FieldStaff', isActive: true }],
        page: 1,
        pageSize: 100,
        totalCount: 1,
      }),
    ),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    deactivate: vi.fn(),
    resetPassword: vi.fn(),
  };
  const snack = { success: vi.fn(), error: vi.fn(), undoable: vi.fn() };
  const assign = { pick: vi.fn().mockResolvedValue(opts.assignResult ?? 7) };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: JobsApi, useValue: jobs },
      { provide: UsersApi, useValue: users },
      { provide: SnackbarService, useValue: snack },
      { provide: AssignDialogService, useValue: assign },
      {
        provide: ActivatedRoute,
        useValue: { queryParamMap: queryParamMap.asObservable() },
      },
    ],
  });
  const fixture = TestBed.createComponent(Schedule);
  fixture.detectChanges();
  return { fixture, jobs, users, snack, assign, router: TestBed.inject(Router) };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  await fixture.whenStable();
  await fixture.whenStable();
  fixture.detectChanges();
}

interface Harness {
  date: () => string;
  view: () => string;
  schedule: () => ScheduleDto | null;
  unassignedPills: () => { job: JobDto }[];
  staffRows: () => { user: UserRef; pills: unknown[] }[];
  shift: (d: number) => void;
  setView: (v: 'day' | 'week') => void;
  onPillClick: (p: { job: JobDto }, assigned: boolean) => Promise<void>;
}

describe('Schedule', () => {
  it('loads today when no date is in the URL', async () => {
    const { fixture, jobs } = setup();
    await settle(fixture);
    expect(jobs.getSchedule).toHaveBeenCalledWith({ from: todayIso(), to: todayIso() });
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.view()).toBe('day');
  });

  it('renders no unassigned pills when the schedule has none', async () => {
    const { fixture } = setup({ schedule: schedule([], []) });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.unassignedPills()).toHaveLength(0);
  });

  it('builds one unassigned pill per unassigned job', async () => {
    const { fixture } = setup({ schedule: schedule([job({ id: 1 })], []) });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.unassignedPills()).toHaveLength(1);
  });

  it('builds a staff row per schedule staff entry', async () => {
    const user: UserRef = { id: 7, fullName: 'Usman Ali' };
    const { fixture } = setup({
      schedule: schedule([], [{ user, jobs: [job({ id: 2, assignedTo: user })] }]),
    });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    const rows = comp.staffRows();
    expect(rows).toHaveLength(1);
    expect(rows[0].user).toEqual(user);
    expect(rows[0].pills).toHaveLength(1);
  });

  it('a prev-day shift updates the URL date', async () => {
    const { fixture, router } = setup();
    await settle(fixture);
    const spy = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.shift(-1);
    expect(spy).toHaveBeenCalled();
    const extras = spy.mock.calls[0][1] as { queryParams: { date?: string | null } };
    expect(typeof extras.queryParams.date).toBe('string');
  });

  it('clicking an assigned pill navigates to the job detail', async () => {
    const { fixture, router } = setup({
      schedule: schedule(
        [],
        [
          {
            user: { id: 7, fullName: 'X' },
            jobs: [job({ id: 42, assignedTo: { id: 7, fullName: 'X' } })],
          },
        ],
      ),
    });
    await settle(fixture);
    const spy = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const comp = fixture.componentInstance as unknown as Harness;
    const pill = comp.staffRows()[0].pills[0] as { job: JobDto };
    await comp.onPillClick(pill, true);
    expect(spy).toHaveBeenCalledWith(['/jobs', 42]);
  });

  it('clicking an unassigned pill opens the assign dialog and calls assign', async () => {
    const j = job({ id: 99, version: 4 });
    const { fixture, assign, jobs, snack } = setup({ schedule: schedule([j], []) });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    const pill = comp.unassignedPills()[0];
    await comp.onPillClick(pill, false);
    expect(assign.pick).toHaveBeenCalled();
    expect(jobs.assign).toHaveBeenCalledWith(99, { staffId: 7, version: 4 });
    expect(snack.success).toHaveBeenCalled();
  });

  it('shows the error state when the schedule fails to load', async () => {
    const { fixture } = setup({ scheduleError: true });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as { state: () => string };
    expect(comp.state()).toBe('error');
  });

  it('view=week fetches a Mon–Sun range from getSchedule', async () => {
    const { fixture, jobs } = setup({
      queryParams: { view: 'week', date: '2026-12-16' },
    });
    await settle(fixture);
    expect(jobs.getSchedule).toHaveBeenCalledWith({ from: '2026-12-14', to: '2026-12-20' });
  });

  it('Prev in week view shifts the URL by seven days', async () => {
    const { fixture, router } = setup({ queryParams: { view: 'week', date: '2026-12-16' } });
    await settle(fixture);
    const spy = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.shift(-1);
    const extras = spy.mock.calls[0][1] as { queryParams: { date?: string } };
    expect(extras.queryParams.date).toBe('2026-12-09'); // 2026-12-16 minus 7
  });

  it('weekRows buckets jobs into their day column', async () => {
    const user: UserRef = { id: 7, fullName: 'Usman Ali' };
    const { fixture } = setup({
      queryParams: { view: 'week', date: '2026-12-14' },
      schedule: schedule(
        [],
        [
          {
            user,
            jobs: [
              job({ id: 1, assignedTo: user, jobDate: '2026-12-15' }),
              job({ id: 2, assignedTo: user, jobDate: '2026-12-17' }),
              job({ id: 3, assignedTo: user, jobDate: '2026-12-17' }),
            ],
          },
        ],
      ),
    });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as {
      weekRows: () => { cells: { day: { iso: string }; pills: unknown[] }[] }[];
    };
    const row = comp.weekRows()[0];
    const byDay = Object.fromEntries(row.cells.map((c) => [c.day.iso, c.pills.length]));
    expect(byDay['2026-12-15']).toBe(1);
    expect(byDay['2026-12-17']).toBe(2);
    expect(byDay['2026-12-14']).toBe(0);
  });

  it('setView flips the URL between day and week', async () => {
    const { fixture, router } = setup();
    await settle(fixture);
    const spy = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.setView('week');
    const extras = spy.mock.calls[0][1] as { queryParams: { view: string | null } };
    expect(extras.queryParams.view).toBe('week');
  });
});
