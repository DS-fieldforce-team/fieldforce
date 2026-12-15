import { HttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { appConfig } from './app.config';

describe('XSRF protection', () => {
  let http: HttpClient;
  let backend: HttpTestingController;

  beforeEach(() => {
    document.cookie = 'XSRF-TOKEN=token-from-the-api; path=/';
    TestBed.configureTestingModule({
      providers: [...appConfig.providers, provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
    backend.expectOne('/api/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
  });

  afterEach(() => {
    backend.verify();
    document.cookie = 'XSRF-TOKEN=; path=/; max-age=0';
  });

  it('copies the XSRF-TOKEN cookie into X-XSRF-TOKEN on a change request', () => {
    http.post('/api/jobs/1/start', {}).subscribe();
    const request = backend.expectOne('/api/jobs/1/start');
    expect(request.request.headers.get('X-XSRF-TOKEN')).toBe('token-from-the-api');
    request.flush({});
  });

  it('does not add the header to a read request', () => {
    http.get('/api/auth/me').subscribe();
    const request = backend.expectOne('/api/auth/me');
    expect(request.request.headers.has('X-XSRF-TOKEN')).toBe(false);
    request.flush({});
  });
});
