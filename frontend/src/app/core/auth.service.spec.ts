import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { AuthService, CurrentUser, landingFor } from './auth.service';

const planner: CurrentUser = {
  id: 2,
  fullName: 'Sana Planner',
  email: 'planner@fieldforce.test',
  role: 'Planner',
  mustChangePassword: false,
};

describe('AuthService', () => {
  let auth: AuthService;
  let backend: HttpTestingController;
  let router: Router;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    auth = TestBed.inject(AuthService);
    backend = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
  });

  afterEach(() => backend.verify());

  it('lands Admin and Planner on the dashboard and FieldStaff on My day', () => {
    expect(landingFor('Admin')).toBe('/dashboard');
    expect(landingFor('Planner')).toBe('/dashboard');
    expect(landingFor('FieldStaff')).toBe('/field/today');
  });

  it('load() keeps the user the API returns', async () => {
    const done = auth.load();
    backend.expectOne('/api/auth/me').flush(planner);
    await done;
    expect(auth.user()).toEqual(planner);
  });

  it.each([401, 500, 0])('load() leaves nobody signed in on status %i', async (status) => {
    const done = auth.load();
    backend.expectOne('/api/auth/me').flush({}, { status, statusText: 'x' });
    await done;
    expect(auth.user()).toBeNull();
  });

  it('keeps no token or user anywhere in browser storage', async () => {
    const done = auth.login('planner@fieldforce.test', 'Demo@12345');
    backend.expectOne('/api/auth/login').flush({ user: planner, expiresAt: 'x' });
    await Promise.resolve();
    backend.expectOne('/api/auth/me').flush(planner);
    await done;
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it('login() rejects with the HTTP error and signs nobody in on a wrong password', async () => {
    const done = auth.login('planner@fieldforce.test', 'nope');
    backend.expectOne('/api/auth/login').flush({}, { status: 401, statusText: 'x' });
    await expect(done).rejects.toMatchObject({ status: 401 });
    expect(auth.user()).toBeNull();
  });

  it('logout() clears the user and goes to the login page, even if the call fails', async () => {
    auth.user.set(planner);
    const done = auth.logout();
    backend.expectOne('/api/auth/logout').flush({}, { status: 500, statusText: 'x' });
    await expect(done).rejects.toBeTruthy();
    expect(auth.user()).toBeNull();
    expect(router.navigateByUrl).toHaveBeenCalledWith('/login');
  });

  it('expire() clears the user, flags the session and goes to the login page', () => {
    auth.user.set(planner);
    auth.expire();
    expect(auth.user()).toBeNull();
    expect(auth.sessionExpired()).toBe(true);
    expect(router.navigateByUrl).toHaveBeenCalledWith('/login');
  });
});
