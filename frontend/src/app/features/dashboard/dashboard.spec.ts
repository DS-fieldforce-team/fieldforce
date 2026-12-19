import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { Dashboard } from './dashboard';
import { AttentionJob, DashboardSummary, todayInKarachi } from './dashboard.service';

const summary: DashboardSummary = { completedToday: 14, inProgress: 5, overdue: 3, unassigned: 4 };

function job(overrides: Partial<AttentionJob>): AttentionJob {
  return {
    id: 1,
    title: 'AC repair',
    siteName: 'Packages Mall',
    jobDate: todayInKarachi(),
    windowStart: '08:00',
    windowEnd: '09:00',
    status: 'Started',
    priority: 'Urgent',
    assignedTo: { id: 7, fullName: 'Hira Khan' },
    reason: 'overdue',
    ...overrides,
  };
}

describe('Dashboard', () => {
  let backend: HttpTestingController;
  const today = todayInKarachi();

  function render() {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    backend = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(Dashboard);
    fixture.detectChanges();
    return fixture;
  }

  /** The service resolves promises after the flush: let them finish, then redraw. */
  async function settle(fixture: ReturnType<typeof render>) {
    await new Promise((resolve) => setTimeout(resolve));
    fixture.detectChanges();
  }

  async function answer(
    fixture: ReturnType<typeof render>,
    items: AttentionJob[],
    totalCount = items.length,
  ) {
    backend.expectOne(`/api/dashboard/summary?date=${today}`).flush(summary);
    backend.expectOne(`/api/dashboard/attention?date=${today}`).flush({ items, totalCount });
    await settle(fixture);
    return fixture.nativeElement as HTMLElement;
  }

  afterEach(() => backend.verify());

  it('shows a loading state until the answers arrive', () => {
    const page = render().nativeElement as HTMLElement;
    expect(page.querySelectorAll('[aria-busy="true"]').length).toBe(2);
    expect(page.querySelector('.counter-value')).toBeNull();
    backend.expectOne(`/api/dashboard/summary?date=${today}`);
    backend.expectOne(`/api/dashboard/attention?date=${today}`);
  });

  it('shows the four counters', async () => {
    const page = await answer(render(), []);
    const counters = [...page.querySelectorAll('.counter')].map((c) =>
      [...c.querySelectorAll('span')].map((s) => s.textContent!.trim()),
    );
    expect(counters).toEqual([
      ['Completed today', '14', 'jobs finished today'],
      ['In progress', '5', 'started, not finished'],
      ['Overdue', '3', 'window passed, not done'],
      ['Not yet assigned', '4', 'today and later'],
    ]);
  });

  it.each([
    [0, { status: 'Completed', from: today, to: today }],
    [1, { status: 'Started' }],
    [2, { overdue: 'true', to: today }],
    [3, { unassigned: 'true', from: today }],
  ])('opens the filtered job list when counter %i is clicked', async (index, filter) => {
    const fixture = render();
    const page = await answer(fixture, []);
    const router = TestBed.inject(Router);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);

    (page.querySelectorAll('a.counter')[index] as HTMLAnchorElement).click();

    const url = vi.mocked(router.navigateByUrl).mock.calls[0][0];
    const tree = router.parseUrl(router.serializeUrl(url as ReturnType<Router['parseUrl']>));
    expect(tree.root.children['primary'].segments.map((s) => s.path)).toEqual(['jobs']);
    expect(tree.queryParams).toEqual(filter);
  });

  it('lists the jobs that need attention with who, when and why', async () => {
    const page = await answer(render(), [
      job({}),
      job({
        id: 2,
        title: 'Pump check',
        priority: 'High',
        status: 'Created',
        assignedTo: null,
        reason: 'unassigned',
        windowStart: '11:00',
        windowEnd: '12:00',
      }),
    ]);
    const rows = [...page.querySelectorAll('.job')].map((r) =>
      r.textContent!.replace(/\s+/g, ' ').trim(),
    );
    expect(rows[0]).toContain('AC repair URGENT');
    expect(rows[0]).toContain('Packages Mall');
    expect(rows[0]).toContain('08:00–09:00');
    expect(rows[0]).toContain('Hira Khan');
    expect(rows[0]).toContain('Started · overdue');
    expect(rows[1]).toContain('Pump check HIGH');
    expect(rows[1]).toContain('Unassigned');
    expect(rows[1]).toContain('Assign');
    expect(page.querySelector('.more')).toBeNull();
  });

  it('says how many jobs are not shown when the list is cut short', async () => {
    const page = await answer(render(), [job({})], 57);
    expect(page.querySelector('.more')!.textContent).toContain('Showing 1 of 57');
  });

  it('shows an empty state when nothing needs attention', async () => {
    const page = await answer(render(), []);
    expect(page.textContent).toContain('Nothing needs attention');
    expect(page.querySelector('.job')).toBeNull();
  });

  it('shows an error with a Retry button that loads again', async () => {
    const fixture = render();
    backend
      .expectOne(`/api/dashboard/summary?date=${today}`)
      .flush({}, { status: 500, statusText: 'Server Error' });
    backend.expectOne(`/api/dashboard/attention?date=${today}`).flush({ items: [], totalCount: 0 });
    await settle(fixture);
    const page = fixture.nativeElement as HTMLElement;
    expect(page.querySelector('[role="alert"]')!.textContent).toContain(
      "Couldn't load the dashboard",
    );

    (page.querySelector('button')! as HTMLButtonElement).click();
    expect(await answer(fixture, [])).toBeTruthy();
    expect(page.querySelector('[role="alert"]')).toBeNull();
    expect(page.querySelector('.counter-value')!.textContent).toContain('14');
  });
});
