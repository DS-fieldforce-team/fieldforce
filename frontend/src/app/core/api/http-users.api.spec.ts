import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HttpUsersApi } from './http-users.api';

describe('HttpUsersApi', () => {
  let api: HttpUsersApi;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), HttpUsersApi],
    });
    api = TestBed.inject(HttpUsersApi);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('lists users with isActive=false kept as a filter', () => {
    api.list({ role: 'FieldStaff', isActive: false, pageSize: 100 }).subscribe();
    const request = backend.expectOne((r) => r.url === '/api/users');
    expect(request.request.params.get('role')).toBe('FieldStaff');
    expect(request.request.params.get('isActive')).toBe('false');
    expect(request.request.params.get('pageSize')).toBe('100');
    request.flush({ items: [], page: 1, pageSize: 100, totalCount: 0 });
  });

  it('creates and updates a user', () => {
    api
      .create({
        fullName: 'Zara',
        email: 'zara@x.test',
        password: 'Secret@123',
        role: 'FieldStaff',
      })
      .subscribe();
    api
      .update(7, { fullName: 'Zara', email: 'zara@x.test', role: 'FieldStaff', isActive: true })
      .subscribe();
    expect(backend.expectOne({ method: 'POST', url: '/api/users' }).request.body.role).toBe(
      'FieldStaff',
    );
    expect(backend.expectOne({ method: 'PUT', url: '/api/users/7' }).request.body.isActive).toBe(
      true,
    );
  });

  it('resets a password with { newPassword }', () => {
    api.resetPassword(7, 'NewSecret@1').subscribe();
    const request = backend.expectOne('/api/users/7/reset-password');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ newPassword: 'NewSecret@1' });
    request.flush(null, { status: 204, statusText: 'No Content' });
  });

  it('passes a 403 for a non-admin on to the caller', () => {
    let status: number | undefined;
    api.list({}).subscribe({ error: (e) => (status = e.status) });
    backend
      .expectOne((r) => r.url === '/api/users')
      .flush({}, { status: 403, statusText: 'Forbidden' });
    expect(status).toBe(403);
  });
});
