import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { Router, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { JobsApi } from '../../core/api/jobs.api';
import { JobDto, JobStatus, Priority, UserDto } from '../../core/api/models';
import { PagedResult } from '../../core/api/paged';
import { UsersApi } from '../../core/api/users.api';
import { Jobs } from './jobs';

const STAFF: UserDto[] = [
  { id: 10, fullName: 'Usman Ali', email: 'u@x', role: 'FieldStaff', isActive: true },
  { id: 11, fullName: 'Hira Khan', email: 'h@x', role: 'FieldStaff', isActive: true },
];

function makeJob(partial: Partial<JobDto> = {}): JobDto {
  return {
    id: 1,
    title: 'Boiler service',
    description: '',
    site: {
      id: 1,
      customerId: 1,
      name: 'Gulberg Heights',
      address: '',
      latitude: 0,
      longitude: 0,
      customer: { id: 1, name: 'Nishat Mills', contactName: '', phone: '', email: '' },
    },
    jobDate: '2026-12-14',
    windowStart: '09:00:00',
    windowEnd: '10:00:00',
    priority: Priority.High,
    assignedTo: { id: 10, fullName: 'Usman Ali' },
    status: JobStatus.Started,
    failureReason: null,
    isOverdue: false,
    version: 1,
    ...partial,
  };
}

function page(items: JobDto[], total = items.length): PagedResult<JobDto> {
  return { items, page: 1, pageSize: 20, totalCount: total };
}

function setup(
  opts: { list?: ReturnType<typeof vi.fn>; usersList?: ReturnType<typeof vi.fn> } = {},
) {
  const jobs = {
    list:
      opts.list ??
      vi.fn().mockReturnValue(of(page([makeJob(), makeJob({ id: 2, title: 'Meter read' })]))),
    getSchedule: vi
      .fn()
      .mockReturnValue(
        of({ unassigned: [], staff: [{ user: { id: 12, fullName: 'Zara Field' }, jobs: [] }] }),
      ),
    getMine: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    getHistory: vi.fn(),
    assign: vi.fn(),
    unassign: vi.fn(),
    start: vi.fn(),
    complete: vi.fn(),
    fail: vi.fn(),
  };
  const users = {
    list:
      opts.usersList ??
      vi.fn().mockReturnValue(of({ items: STAFF, page: 1, pageSize: 100, totalCount: 2 })),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    deactivate: vi.fn(),
    resetPassword: vi.fn(),
  };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'jobs', component: Jobs }]),
      { provide: JobsApi, useValue: jobs },
      { provide: UsersApi, useValue: users },
    ],
  });
  const router = TestBed.inject(Router);
  return { jobs, users, router };
}

async function openAt(router: Router, url: string) {
  await router.navigateByUrl(url);
  const fixture = TestBed.createComponent(Jobs);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

describe('Jobs list', () => {
  it('calls the API with the default next-7-days range', async () => {
    const { jobs, router } = setup();
    await openAt(router, '/jobs');
    expect(jobs.list).toHaveBeenCalledTimes(1);
    const call = jobs.list.mock.calls[0][0];
    expect(call.pageSize).toBe(20);
    expect(call.page).toBe(1);
    expect(call.from).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(call.to).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(call.status).toBeUndefined();
    expect(call.assignedTo).toBeUndefined();
  });

  it('renders a row per job with site, when, and the status chip', async () => {
    const { router } = setup();
    const fixture = await openAt(router, '/jobs');
    const rows = fixture.debugElement.queryAll(By.css('tbody tr'));
    expect(rows).toHaveLength(2);
    expect(rows[0].nativeElement.textContent).toContain('Boiler service');
    expect(rows[0].nativeElement.textContent).toContain('Gulberg Heights');
    expect(rows[0].nativeElement.textContent).toContain('Mon 14 · 09:00–10:00');
    expect(fixture.debugElement.query(By.css('app-status-chip'))).toBeTruthy();
    expect(fixture.debugElement.query(By.css('app-priority-badge'))).toBeTruthy();
  });

  it('reads the status filter from the URL', async () => {
    const { jobs, router } = setup();
    await openAt(router, '/jobs?status=Assigned');
    expect(jobs.list).toHaveBeenCalledTimes(1);
    expect(jobs.list.mock.calls[0][0]).toMatchObject({ status: 'Assigned' });
  });

  it('writes status back to the URL when the select changes', async () => {
    const { router } = setup();
    const fixture = await openAt(router, '/jobs');
    const comp = fixture.componentInstance as unknown as {
      onStatusChange: (s: string) => void;
    };
    comp.onStatusChange('Completed');
    await fixture.whenStable();
    expect(router.url).toContain('status=Completed');
  });

  it('reflects the Unassigned staff filter as ?assignedTo=unassigned', async () => {
    const { router } = setup();
    const fixture = await openAt(router, '/jobs');
    const comp = fixture.componentInstance as unknown as {
      onStaffChange: (v: string) => void;
    };
    comp.onStaffChange('unassigned');
    await fixture.whenStable();
    expect(router.url).toContain('assignedTo=unassigned');
  });

  it('clears every filter when Clear filters is pressed', async () => {
    const { router } = setup();
    const fixture = await openAt(router, '/jobs?q=pump&status=Started&page=3');
    const comp = fixture.componentInstance as unknown as { clearFilters: () => void };
    comp.clearFilters();
    await fixture.whenStable();
    expect(router.url).toBe('/jobs');
  });

  it('shows the empty state when the list is empty', async () => {
    const list = vi.fn().mockReturnValue(of(page([], 0)));
    const { router } = setup({ list });
    const fixture = await openAt(router, '/jobs');
    expect(fixture.nativeElement.textContent).toContain('No jobs match these filters.');
  });

  it('shows the error state when the fetch fails', async () => {
    const list = vi.fn().mockReturnValue(throwError(() => new Error('boom')));
    const { router } = setup({ list });
    const fixture = await openAt(router, '/jobs');
    expect(fixture.nativeElement.textContent).toContain('Could not load jobs.');
  });

  it('pages forward writes ?page=2', async () => {
    const { router } = setup({
      list: vi
        .fn()
        .mockReturnValue(of({ items: [makeJob()], page: 1, pageSize: 20, totalCount: 50 })),
    });
    const fixture = await openAt(router, '/jobs');
    const comp = fixture.componentInstance as unknown as { nextPage: () => void };
    comp.nextPage();
    await fixture.whenStable();
    expect(router.url).toContain('page=2');
  });

  it('lists the staff from /users for an Admin', async () => {
    const { jobs, router } = setup();
    const fixture = await openAt(router, '/jobs');
    const names = fixture.debugElement
      .queryAll(By.css('option'))
      .map((o) => o.nativeElement.textContent.trim());
    expect(names).toEqual(expect.arrayContaining(['Usman Ali', 'Hira Khan']));
    expect(jobs.getSchedule).not.toHaveBeenCalled();
  });

  it('falls back to the schedule staff when /users is forbidden (Planner)', async () => {
    const { jobs, router } = setup({
      usersList: vi.fn().mockReturnValue(throwError(() => ({ status: 403 }))),
    });
    const fixture = await openAt(router, '/jobs');
    await fixture.whenStable();
    fixture.detectChanges();
    const names = fixture.debugElement
      .queryAll(By.css('option'))
      .map((o) => o.nativeElement.textContent.trim());
    expect(jobs.getSchedule).toHaveBeenCalledTimes(1);
    expect(names).toContain('Zara Field');
  });

  it('passes the overdue flag and an explicit range from a dashboard link to the API', async () => {
    const { jobs, router } = setup();
    await openAt(router, '/jobs?overdue=true&to=2026-12-20');
    expect(jobs.list).toHaveBeenCalledTimes(1);
    expect(jobs.list.mock.calls[0][0]).toMatchObject({
      overdue: true,
      from: undefined,
      to: '2026-12-20',
    });
  });

  it('treats ?unassigned=true like the Unassigned staff filter', async () => {
    const { jobs, router } = setup();
    const fixture = await openAt(router, '/jobs?unassigned=true&from=2026-12-20');
    expect(jobs.list.mock.calls[0][0]).toMatchObject({ unassigned: true, from: '2026-12-20' });
    const staff = fixture.debugElement.queryAll(By.css('select'))[2].nativeElement;
    expect(staff.value).toBe('unassigned');
  });

  it('sends overdue when the Overdue only box is ticked', async () => {
    const { jobs, router } = setup();
    const fixture = await openAt(router, '/jobs');
    const box = fixture.debugElement.query(By.css('input[type=checkbox]')).nativeElement;
    box.checked = true;
    box.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    expect(router.url).toContain('overdue=true');
    expect(jobs.list.mock.calls.at(-1)![0]).toMatchObject({ overdue: true });
  });
});
