import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Login } from './login';

describe('Login', () => {
  let backend: HttpTestingController;
  let router: Router;

  function render() {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    backend = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const fixture = TestBed.createComponent(Login);
    fixture.detectChanges();
    return fixture;
  }

  function fill(page: HTMLElement, email: string, password: string) {
    const inputs = page.querySelectorAll('input');
    for (const [input, value] of [
      [inputs[0], email],
      [inputs[1], password],
    ] as const) {
      input.value = value;
      input.dispatchEvent(new Event('input'));
    }
  }

  async function submit(fixture: ReturnType<typeof render>) {
    (fixture.nativeElement as HTMLElement)
      .querySelector('form')!
      .dispatchEvent(new Event('submit'));
    await fixture.whenStable();
  }

  afterEach(() => backend.verify());

  it('lets the person show and hide the password they type', () => {
    const fixture = render();
    const page = fixture.nativeElement as HTMLElement;
    const input = page.querySelector<HTMLInputElement>('#password')!;
    const toggle = page.querySelector<HTMLButtonElement>('.password__toggle')!;
    expect(input.type).toBe('password');
    toggle.click();
    fixture.detectChanges();
    expect(input.type).toBe('text');
    expect(toggle.getAttribute('aria-pressed')).toBe('true');
    toggle.click();
    fixture.detectChanges();
    expect(input.type).toBe('password');
  });

  it('does not call the API while the form is empty or the email is wrong', async () => {
    const fixture = render();
    await submit(fixture);
    fill(fixture.nativeElement, 'not-an-email', 'x');
    await submit(fixture);
    backend.expectNone('/api/auth/login');
  });

  it('shows what to fix under each field after a submit', async () => {
    const fixture = render();
    await submit(fixture);
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Enter your email address');
    expect(page.textContent).toContain('Enter your password');
    expect(page.querySelector('#email')!.getAttribute('aria-describedby')).toBe('email-error');
  });

  it.each([
    ['Planner', '/dashboard'],
    ['Admin', '/dashboard'],
    ['FieldStaff', '/field/today'],
  ] as const)('sends a %s to %s after signing in', async (role, landing) => {
    const fixture = render();
    fill(fixture.nativeElement, ' usman@fieldforce.test ', 'Demo@12345');
    const done = submit(fixture);
    const login = backend.expectOne('/api/auth/login');
    expect(login.request.body).toEqual({ email: 'usman@fieldforce.test', password: 'Demo@12345' });
    login.flush({ user: { id: 4, fullName: 'Usman', role }, expiresAt: 'x' });
    await Promise.resolve();
    backend
      .expectOne('/api/auth/me')
      .flush({ id: 4, fullName: 'Usman', email: 'usman@fieldforce.test', role });
    await done;
    await fixture.whenStable();
    expect(router.navigateByUrl).toHaveBeenCalledWith(landing);
  });

  it('shows "email or password is incorrect" for a 401 and stays on the page', async () => {
    const fixture = render();
    fill(fixture.nativeElement, 'usman@fieldforce.test', 'nope');
    const done = submit(fixture);
    backend.expectOne('/api/auth/login').flush({}, { status: 401, statusText: 'Unauthorized' });
    await done;
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Email or password is incorrect.');
    expect(router.navigateByUrl).not.toHaveBeenCalled();
  });

  it.each([
    [0, 'Cannot reach the server'],
    [400, 'Reload the page'],
    [429, 'Too many attempts'],
    [500, 'Something went wrong'],
  ])('shows a clear message for status %i', async (status, text) => {
    const fixture = render();
    fill(fixture.nativeElement, 'usman@fieldforce.test', 'x');
    const done = submit(fixture);
    backend.expectOne('/api/auth/login').flush({}, { status, statusText: 'x' });
    await done;
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain(text);
  });

  it('shows "session expired" when the session ended', () => {
    const fixture = render();
    TestBed.inject(AuthService).sessionExpired.set(true);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Your session expired');
  });
});
