import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HttpJobsApi } from './http-jobs.api';
import { JobCreate, JobStatusResult } from './models';

describe('HttpJobsApi', () => {
  let api: HttpJobsApi;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), HttpJobsApi],
    });
    api = TestBed.inject(HttpJobsApi);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('lists jobs with only the filters that are set', () => {
    api.list({ from: '2026-12-19', to: '2026-12-25', assignedTo: 4, page: 2 }).subscribe();
    const request = backend.expectOne((r) => r.url === '/api/jobs');
    expect(request.request.method).toBe('GET');
    expect(request.request.params.keys().sort()).toEqual(['assignedTo', 'from', 'page', 'to']);
    expect(request.request.params.get('assignedTo')).toBe('4');
    request.flush({ items: [], page: 2, pageSize: 20, totalCount: 0 });
  });

  it('sends unassigned=true and leaves out an empty status', () => {
    api.list({ unassigned: true, status: undefined }).subscribe();
    const request = backend.expectOne((r) => r.url === '/api/jobs');
    expect(request.request.params.keys()).toEqual(['unassigned']);
    expect(request.request.params.get('unassigned')).toBe('true');
    request.flush({ items: [], page: 1, pageSize: 20, totalCount: 0 });
  });

  it('reads the schedule and my jobs with their dates', () => {
    api.getSchedule({ from: '2026-12-19', to: '2026-12-19' }).subscribe();
    api.getMine('2026-12-19').subscribe();
    const schedule = backend.expectOne((r) => r.url === '/api/jobs/schedule');
    expect(schedule.request.params.get('from')).toBe('2026-12-19');
    schedule.flush({ unassigned: [], staff: [] });
    const mine = backend.expectOne((r) => r.url === '/api/jobs/mine');
    expect(mine.request.params.get('date')).toBe('2026-12-19');
    mine.flush([]);
  });

  it('creates a job with a POST body', () => {
    const input: JobCreate = {
      title: 'Pump check',
      description: '',
      siteId: 1,
      jobDate: '2026-12-19',
      windowStart: '09:00',
      windowEnd: '10:00',
      priority: 'High',
      assignedTo: 4,
    };
    api.create(input).subscribe();
    const request = backend.expectOne('/api/jobs');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual(input);
    request.flush({});
  });

  it('posts a status action to /api/jobs/{id}/{verb}', () => {
    let result: JobStatusResult | undefined;
    api.assign(31, { staffId: 4, version: 2 }).subscribe((r) => (result = r));
    const request = backend.expectOne('/api/jobs/31/assign');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ staffId: 4, version: 2 });
    request.flush({ id: 31, status: 'Assigned', failureReason: null });
    expect(result?.status).toBe('Assigned');
  });

  it('passes a 409 on to the caller', () => {
    let status: number | undefined;
    api.unassign(31, { version: 1 }).subscribe({ error: (e) => (status = e.status) });
    backend.expectOne('/api/jobs/31/unassign').flush({}, { status: 409, statusText: 'Conflict' });
    expect(status).toBe(409);
  });

  it('deletes a job and reads its history', () => {
    api.remove(7).subscribe();
    api.getHistory(7).subscribe();
    expect(backend.expectOne('/api/jobs/7').request.method).toBe('DELETE');
    expect(backend.expectOne('/api/jobs/7/history').request.method).toBe('GET');
  });
});
