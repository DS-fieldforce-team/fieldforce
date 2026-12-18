import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { DutyService, dutyErrorMessage } from './duty.service';

describe('DutyService', () => {
  let service: DutyService;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(DutyService);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('starts off duty and not loaded', () => {
    expect(service.onDuty()).toBe(false);
    expect(service.loaded()).toBe(false);
  });

  it('loads the open duty session from /api/duty/me', async () => {
    const done = service.load();
    backend.expectOne('/api/duty/me').flush({ onDuty: true, startedAt: '2026-12-18T04:00:00Z' });
    await done;
    expect(service.onDuty()).toBe(true);
    expect(service.startedAt()).toBe('2026-12-18T04:00:00Z');
    expect(service.loaded()).toBe(true);
  });

  it('goes on duty with POST /api/duty/start', async () => {
    const done = service.start();
    const request = backend.expectOne('/api/duty/start');
    expect(request.request.method).toBe('POST');
    request.flush({ onDuty: true, startedAt: '2026-12-18T04:00:00Z' });
    await done;
    expect(service.onDuty()).toBe(true);
  });

  it('goes off duty with POST /api/duty/end', async () => {
    service.onDuty.set(true);
    const done = service.end();
    const request = backend.expectOne('/api/duty/end');
    expect(request.request.method).toBe('POST');
    request.flush({ onDuty: false, startedAt: null });
    await done;
    expect(service.onDuty()).toBe(false);
    expect(service.startedAt()).toBeNull();
  });

  it('is busy while a request is in flight and ignores a second one', async () => {
    const done = service.start();
    expect(service.busy()).toBe(true);
    void service.start();
    backend.expectOne('/api/duty/start').flush({ onDuty: true, startedAt: null });
    await done;
    expect(service.busy()).toBe(false);
  });

  it('keeps the old state and says what to do when a request fails', async () => {
    service.onDuty.set(true);
    const done = service.end();
    backend.expectOne('/api/duty/end').flush(null, { status: 500, statusText: 'Server Error' });
    await done;
    expect(service.onDuty()).toBe(true);
    expect(service.error()).toBe('Something went wrong. Try again to go off duty.');
    expect(service.busy()).toBe(false);
  });

  it('clears the old error when the next request starts', async () => {
    const failed = service.start();
    backend.expectOne('/api/duty/start').error(new ProgressEvent('error'));
    await failed;
    expect(service.error()).toContain('Cannot reach the server');
    const again = service.start();
    expect(service.error()).toBeNull();
    backend.expectOne('/api/duty/start').flush({ onDuty: true, startedAt: null });
    await again;
  });

  it('switches to off duty when told the API has no open session', () => {
    service.onDuty.set(true);
    service.startedAt.set('2026-12-18T04:00:00Z');
    service.markOffDuty();
    expect(service.onDuty()).toBe(false);
    expect(service.startedAt()).toBeNull();
  });

  it('words an unreachable server differently from other failures', () => {
    const offline = new HttpErrorResponse({ status: 0 });
    expect(dutyErrorMessage(offline, 'go on duty')).toBe(
      'Cannot reach the server. Check your connection and go on duty.',
    );
  });
});
