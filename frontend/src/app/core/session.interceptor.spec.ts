import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from './auth.service';
import { sessionInterceptor } from './session.interceptor';

describe('sessionInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;
  let auth: AuthService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([sessionInterceptor])),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
    auth = TestBed.inject(AuthService);
    vi.spyOn(auth, 'expire').mockImplementation(() => undefined);
  });

  afterEach(() => backend.verify());

  function fail(status: number) {
    let caught: unknown;
    http.get('/api/jobs').subscribe({ error: (error) => (caught = error) });
    backend.expectOne('/api/jobs').flush({}, { status, statusText: 'x' });
    return caught;
  }

  it('ends the session on a 401 while signed in, and still passes the error on', () => {
    auth.user.set({
      id: 1,
      fullName: 'A',
      email: 'a@x.test',
      role: 'Admin',
      mustChangePassword: false,
    });
    expect(fail(401)).toMatchObject({ status: 401 });
    expect(auth.expire).toHaveBeenCalledOnce();
  });

  it('does nothing on a 401 when nobody is signed in (a wrong password, the first check)', () => {
    fail(401);
    expect(auth.expire).not.toHaveBeenCalled();
  });

  it.each([400, 403, 404, 409, 500])('does not end the session on a %i', (status) => {
    auth.user.set({
      id: 1,
      fullName: 'A',
      email: 'a@x.test',
      role: 'Admin',
      mustChangePassword: false,
    });
    fail(status);
    expect(auth.expire).not.toHaveBeenCalled();
  });
});
