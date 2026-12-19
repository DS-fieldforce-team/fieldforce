import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HttpLocationsApi } from './http-locations.api';
import { CurrentLocationDto } from './models';

const usman: CurrentLocationDto = {
  user: { id: 4, fullName: 'Usman Ali' },
  latitude: 24.8607,
  longitude: 67.0011,
  recordedAt: '2026-12-15T04:30:00Z',
  currentJob: { id: 42, title: 'Boiler service' },
};

describe('HttpLocationsApi', () => {
  let api: HttpLocationsApi;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), HttpLocationsApi],
    });
    api = TestBed.inject(HttpLocationsApi);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('gets the current positions from the relative /api URL', () => {
    let received: CurrentLocationDto[] | undefined;
    api.current().subscribe((positions) => (received = positions));
    const request = backend.expectOne('/api/locations/current');
    expect(request.request.method).toBe('GET');
    request.flush([usman]);
    expect(received).toEqual([usman]);
  });

  it('passes an HTTP error on to the caller', () => {
    let status: number | undefined;
    api.current().subscribe({ error: (error) => (status = error.status) });
    backend.expectOne('/api/locations/current').flush({}, { status: 403, statusText: 'Forbidden' });
    expect(status).toBe(403);
  });

  it('posts a ping to /api/locations', () => {
    const ping = { latitude: 24.86, longitude: 67.0, recordedAt: '2026-12-15T04:30:00Z' };
    api.post(ping).subscribe();
    const request = backend.expectOne('/api/locations');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual(ping);
    request.flush(null, { status: 202, statusText: 'Accepted' });
  });
});
