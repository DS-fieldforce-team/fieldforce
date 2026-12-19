import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { AuthService, CurrentUser } from '../../core/auth.service';
import { ChangePassword, changePasswordErrorMessage } from './change-password';
import { HttpErrorResponse } from '@angular/common/http';

const worker: CurrentUser = {
  id: 4,
  fullName: 'Usman Field',
  email: 'usman@fieldforce.test',
  role: 'FieldStaff',
  mustChangePassword: true,
};

describe('ChangePassword', () => {
  let backend: HttpTestingController;
  let router: Router;

  function render() {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    TestBed.inject(AuthService).user.set(worker);
    backend = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const fixture = TestBed.createComponent(ChangePassword);
    fixture.detectChanges();
    return fixture;
  }

  function fill(page: HTMLElement, current: string, next: string, again: string) {
    const inputs = page.querySelectorAll('input');
    for (const [input, value] of [
      [inputs[0], current],
      [inputs[1], next],
      [inputs[2], again],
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

  it('explains why the page is shown to someone with a temporary password', () => {
    const fixture = render();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Your administrator chose your current password',
    );
  });

  it('shows and hides all three password fields with one button', () => {
    const fixture = render();
    const page = fixture.nativeElement as HTMLElement;
    const inputs = Array.from(page.querySelectorAll<HTMLInputElement>('input'));
    expect(inputs.map((i) => i.type)).toEqual(['password', 'password', 'password']);
    page.querySelector<HTMLButtonElement>('.password__toggle')!.click();
    fixture.detectChanges();
    expect(inputs.map((i) => i.type)).toEqual(['text', 'text', 'text']);
  });

  it('does not call the API when the form is empty, short or the two passwords differ', async () => {
    const fixture = render();
    await submit(fixture);
    fill(fixture.nativeElement, 'old-password', 'short', 'short');
    await submit(fixture);
    fill(fixture.nativeElement, 'old-password', 'a-long-new-one', 'another-one-xx');
    await submit(fixture);
    backend.expectNone('/api/auth/change-password');
  });

  it('sends the passwords, reloads the user and goes to the role start page', async () => {
    const fixture = render();
    fill(fixture.nativeElement, 'old-password', 'a-long-new-one', 'a-long-new-one');
    const done = submit(fixture);
    const request = backend.expectOne('/api/auth/change-password');
    expect(request.request.body).toEqual({
      currentPassword: 'old-password',
      newPassword: 'a-long-new-one',
    });
    request.flush({});
    await Promise.resolve();
    backend.expectOne('/api/auth/me').flush({ ...worker, mustChangePassword: false });
    await done;
    await fixture.whenStable();
    expect(router.navigateByUrl).toHaveBeenCalledWith('/field/today');
  });

  it('shows the server message when the current password is wrong', async () => {
    const fixture = render();
    fill(fixture.nativeElement, 'wrong-one-xx', 'a-long-new-one', 'a-long-new-one');
    const done = submit(fixture);
    backend
      .expectOne('/api/auth/change-password')
      .flush(
        { errors: { currentPassword: ['The current password is wrong.'] } },
        { status: 400, statusText: 'Bad Request' },
      );
    await done;
    fixture.detectChanges();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')!.textContent,
    ).toContain('The current password is wrong.');
    expect(router.navigateByUrl).not.toHaveBeenCalled();
  });
});

describe('changePasswordErrorMessage', () => {
  it.each([
    [429, 'Too many attempts. Wait a minute and try again.'],
    [0, 'Cannot reach the server. Check your connection and try again.'],
    [500, 'Something went wrong. Try again.'],
  ])('maps status %i', (status, message) => {
    expect(changePasswordErrorMessage(new HttpErrorResponse({ status }))).toBe(message);
  });
});
