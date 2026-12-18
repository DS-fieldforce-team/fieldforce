import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { DutyService } from './duty.service';
import {
  FAKE_WATCH_ID,
  fakePosition as position,
  fakePositionError as positionError,
  installFakeGeolocation,
} from './fake-geolocation';
import {
  LOCATION_DENIED_MESSAGE,
  LOCATION_SEND_FAILED_MESSAGE,
  LOCATION_UNAVAILABLE_MESSAGE,
  LOCATION_UNSUPPORTED_MESSAGE,
  LocationSharing,
  PING_INTERVAL_SECONDS,
} from './location-sharing.service';

describe('LocationSharing', () => {
  let sharing: LocationSharing;
  let duty: DutyService;
  let backend: HttpTestingController;
  let geo: ReturnType<typeof installFakeGeolocation>;
  const startTime = Date.parse('2026-12-18T05:00:00Z');

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(startTime);
    geo = installFakeGeolocation();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), LocationSharing],
    });
    sharing = TestBed.inject(LocationSharing);
    duty = TestBed.inject(DutyService);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    backend.verify();
    TestBed.resetTestingModule(); // destroys the service while the fake still exists
    vi.useRealTimers();
    geo.remove();
  });

  it('does not watch until started', () => {
    expect(geo.watchesStarted).toBe(0);
    expect(sharing.watching()).toBe(false);
  });

  it('sends the first position at once, in the shape the API expects', () => {
    sharing.start();
    geo.deliver(position(24.86, startTime));
    const request = backend.expectOne('/api/locations');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      latitude: 24.86,
      longitude: 67.01,
      accuracy: 12,
      recordedAt: '2026-12-18T05:00:00.000Z',
    });
    request.flush(null, { status: 202, statusText: 'Accepted' });
  });

  it('sends at most one position every PING_INTERVAL_SECONDS', () => {
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    backend.expectOne('/api/locations').flush(null, { status: 202, statusText: 'Accepted' });

    vi.advanceTimersByTime((PING_INTERVAL_SECONDS - 1) * 1000);
    geo.deliver(position(24.87, Date.now()));
    backend.expectNone('/api/locations');

    vi.advanceTimersByTime(1000);
    geo.deliver(position(24.88, Date.now()));
    const request = backend.expectOne('/api/locations');
    expect(request.request.body.latitude).toBe(24.88);
    request.flush(null, { status: 202, statusText: 'Accepted' });
  });

  it('starts only one watch however often it is started', () => {
    sharing.start();
    sharing.start();
    expect(geo.watchesStarted).toBe(1);
  });

  it('stops the watch with clearWatch and sends nothing more', () => {
    sharing.start();
    sharing.stop();
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
    expect(sharing.watching()).toBe(false);
    geo.deliver(position(24.86, Date.now()));
    backend.expectNone('/api/locations');
  });

  it('stops the watch when it is destroyed', () => {
    sharing.start();
    TestBed.resetTestingModule();
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });

  it('explains a blocked permission, stops watching and does not crash', () => {
    sharing.start();
    geo.fail(positionError(1));
    expect(sharing.problem()).toBe(LOCATION_DENIED_MESSAGE);
    expect(sharing.watching()).toBe(false);
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });

  it('keeps watching when the position is only unavailable for a moment', async () => {
    sharing.start();
    geo.fail(positionError(2));
    expect(sharing.problem()).toBe(LOCATION_UNAVAILABLE_MESSAGE);
    expect(sharing.watching()).toBe(true);
    geo.deliver(position(24.86, Date.now()));
    backend.expectOne('/api/locations').flush(null, { status: 202, statusText: 'Accepted' });
    await vi.advanceTimersByTimeAsync(0);
    expect(sharing.problem()).toBeNull();
  });

  it('says so when the device has no geolocation', () => {
    geo.remove();
    sharing.start();
    expect(sharing.problem()).toBe(LOCATION_UNSUPPORTED_MESSAGE);
    expect(sharing.watching()).toBe(false);
  });

  it('marks the member off duty when the API answers 403 NOT_ON_DUTY', async () => {
    duty.onDuty.set(true);
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    backend
      .expectOne('/api/locations')
      .flush({ code: 'NOT_ON_DUTY' }, { status: 403, statusText: 'Forbidden' });
    await vi.advanceTimersByTimeAsync(0);
    expect(duty.onDuty()).toBe(false);
  });

  it('does not treat another 403 as going off duty', async () => {
    duty.onDuty.set(true);
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    backend
      .expectOne('/api/locations')
      .flush({ code: 'FORBIDDEN' }, { status: 403, statusText: 'Forbidden' });
    await vi.advanceTimersByTimeAsync(0);
    expect(duty.onDuty()).toBe(true);
    expect(sharing.problem()).toBe(LOCATION_SEND_FAILED_MESSAGE);
  });

  it('shows a message when a send fails and clears it after the next one works', async () => {
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    backend.expectOne('/api/locations').flush(null, { status: 500, statusText: 'Server Error' });
    await vi.advanceTimersByTimeAsync(0);
    expect(sharing.problem()).toBe(LOCATION_SEND_FAILED_MESSAGE);

    vi.advanceTimersByTime(PING_INTERVAL_SECONDS * 1000);
    geo.deliver(position(24.87, Date.now()));
    backend.expectOne('/api/locations').flush(null, { status: 202, statusText: 'Accepted' });
    await vi.advanceTimersByTimeAsync(0);
    expect(sharing.problem()).toBeNull();
  });
});
