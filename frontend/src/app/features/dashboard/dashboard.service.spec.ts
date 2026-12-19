import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  AttentionList,
  DashboardService,
  DashboardSummary,
  todayInKarachi,
} from './dashboard.service';

const summary: DashboardSummary = { completedToday: 14, inProgress: 5, overdue: 3, unassigned: 4 };
const attention: AttentionList = { items: [], totalCount: 0 };

describe('DashboardService', () => {
  let service: DashboardService;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(DashboardService);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('asks for the summary and the attention list of the given date', async () => {
    const done = service.load('2026-12-15');
    const summaryCall = backend.expectOne('/api/dashboard/summary?date=2026-12-15');
    const attentionCall = backend.expectOne('/api/dashboard/attention?date=2026-12-15');
    expect(summaryCall.request.method).toBe('GET');
    expect(attentionCall.request.method).toBe('GET');
    summaryCall.flush(summary);
    attentionCall.flush(attention);
    await done;

    expect(service.state()).toBe('ready');
    expect(service.summary()).toEqual(summary);
    expect(service.attention()).toEqual(attention);
  });

  it('is loading until both answers arrive', () => {
    void service.load('2026-12-15');
    backend.expectOne('/api/dashboard/summary?date=2026-12-15').flush(summary);
    expect(service.state()).toBe('loading');
    backend.expectOne('/api/dashboard/attention?date=2026-12-15').flush(attention);
  });

  it('goes to the error state when a request fails, and recovers on a retry', async () => {
    const failed = service.load('2026-12-15');
    backend
      .expectOne('/api/dashboard/summary?date=2026-12-15')
      .flush({}, { status: 500, statusText: 'Server Error' });
    backend.expectOne('/api/dashboard/attention?date=2026-12-15').flush(attention);
    await failed;
    expect(service.state()).toBe('error');

    const retry = service.load('2026-12-15');
    backend.expectOne('/api/dashboard/summary?date=2026-12-15').flush(summary);
    backend.expectOne('/api/dashboard/attention?date=2026-12-15').flush(attention);
    await retry;
    expect(service.state()).toBe('ready');
  });
});

describe('todayInKarachi', () => {
  it('uses the Karachi calendar day, not the UTC one', () => {
    // 20:00 UTC on 14 Dec is already 01:00 on 15 Dec in Karachi (UTC+5).
    expect(todayInKarachi(new Date('2026-12-14T20:00:00Z'))).toBe('2026-12-15');
    expect(todayInKarachi(new Date('2026-12-14T18:59:00Z'))).toBe('2026-12-14');
  });
});
