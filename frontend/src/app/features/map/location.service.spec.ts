import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { LocationService, StaffPosition } from './location.service';

const usman: StaffPosition = {
  user: { id: 4, fullName: 'Usman Ali' },
  latitude: 24.8607,
  longitude: 67.0011,
  recordedAt: '2026-12-15T04:30:00Z',
  currentJob: { id: 42, title: 'Boiler service' },
};

describe('LocationService', () => {
  let service: LocationService;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(LocationService);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('gets the current positions from the relative /api URL', () => {
    let received: StaffPosition[] | undefined;
    service.current().subscribe((positions) => (received = positions));
    const request = backend.expectOne('/api/locations/current');
    expect(request.request.method).toBe('GET');
    request.flush([usman]);
    expect(received).toEqual([usman]);
  });

  it('passes an HTTP error on to the caller', () => {
    let status: number | undefined;
    service.current().subscribe({ error: (error) => (status = error.status) });
    backend.expectOne('/api/locations/current').flush({}, { status: 403, statusText: 'Forbidden' });
    expect(status).toBe(403);
  });
});
