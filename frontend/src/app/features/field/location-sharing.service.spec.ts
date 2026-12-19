import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { LocationsApi } from '../../core/api/locations.api';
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

const problem = (status: number, code: string) =>
  throwError(() => new HttpErrorResponse({ status, error: { code } }));

describe('LocationSharing', () => {
  let sharing: LocationSharing;
  let geo: ReturnType<typeof installFakeGeolocation>;
  const api = { post: vi.fn() };
  const startTime = Date.parse('2026-12-18T05:00:00Z');

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(startTime);
    api.post.mockReset().mockReturnValue(of(undefined));
    geo = installFakeGeolocation();
    TestBed.configureTestingModule({
      providers: [{ provide: LocationsApi, useValue: api }, LocationSharing],
    });
    sharing = TestBed.inject(LocationSharing);
  });

  afterEach(() => {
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
    expect(api.post).toHaveBeenCalledExactlyOnceWith({
      latitude: 24.86,
      longitude: 67.01,
      accuracy: 12,
      recordedAt: '2026-12-18T05:00:00.000Z',
    });
  });

  it('sends at most one position every PING_INTERVAL_SECONDS', () => {
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    vi.advanceTimersByTime((PING_INTERVAL_SECONDS - 1) * 1000);
    geo.deliver(position(24.87, Date.now()));
    expect(api.post).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(1000);
    geo.deliver(position(24.88, Date.now()));
    expect(api.post).toHaveBeenCalledTimes(2);
    expect(api.post.mock.lastCall![0].latitude).toBe(24.88);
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
    expect(api.post).not.toHaveBeenCalled();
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
    await vi.advanceTimersByTimeAsync(0);
    expect(sharing.problem()).toBeNull();
  });

  it('says so when the device has no geolocation', () => {
    geo.remove();
    sharing.start();
    expect(sharing.problem()).toBe(LOCATION_UNSUPPORTED_MESSAGE);
    expect(sharing.watching()).toBe(false);
  });

  it('tells its owner when the API answers 403 NOT_ON_DUTY', async () => {
    const heard = vi.fn();
    sharing.notOnDuty.subscribe(heard);
    api.post.mockReturnValue(problem(403, 'NOT_ON_DUTY'));
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    await vi.advanceTimersByTimeAsync(0);
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it('does not treat another 403 as going off duty', async () => {
    const heard = vi.fn();
    sharing.notOnDuty.subscribe(heard);
    api.post.mockReturnValue(problem(403, 'FORBIDDEN'));
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    await vi.advanceTimersByTimeAsync(0);
    expect(heard).not.toHaveBeenCalled();
    expect(sharing.problem()).toBe(LOCATION_SEND_FAILED_MESSAGE);
  });

  it('shows a message when a send fails and clears it after the next one works', async () => {
    api.post.mockReturnValueOnce(problem(500, 'SERVER_ERROR'));
    sharing.start();
    geo.deliver(position(24.86, Date.now()));
    await vi.advanceTimersByTimeAsync(0);
    expect(sharing.problem()).toBe(LOCATION_SEND_FAILED_MESSAGE);

    vi.advanceTimersByTime(PING_INTERVAL_SECONDS * 1000);
    geo.deliver(position(24.87, Date.now()));
    await vi.advanceTimersByTimeAsync(0);
    expect(sharing.problem()).toBeNull();
  });
});
