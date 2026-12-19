import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { signal } from '@angular/core';
import { AuthService, CurrentUser, Role } from '../../core/auth.service';
import { Shell } from './shell';

function stubAuth(role: Role | null) {
  const user: CurrentUser | null =
    role === null
      ? null
      : {
          id: 1,
          fullName: 'Ada Lovelace',
          email: `${role}@test`,
          role,
          mustChangePassword: false,
        };
  return {
    user: signal(user),
    sessionExpired: signal(false),
    logout: vi.fn().mockResolvedValue(undefined),
  };
}

describe('Shell', () => {
  function render(role: Role | null) {
    const auth = stubAuth(role);
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: AuthService, useValue: auth }],
    });
    const fixture = TestBed.createComponent(Shell);
    fixture.detectChanges();
    return { fixture, auth };
  }

  it('shows the top bar with the user name and initials', () => {
    const { fixture } = render('Planner');
    const bar = fixture.debugElement.query(By.css('.topbar'));
    expect(bar.nativeElement.textContent).toContain('Ada Lovelace');
    expect(fixture.debugElement.query(By.css('.topbar__avatar')).nativeElement.textContent).toBe(
      'AL',
    );
  });

  it('shows the sidebar for Planner and lists five links', () => {
    const { fixture } = render('Planner');
    expect(fixture.debugElement.query(By.css('.sidebar'))).toBeTruthy();
    const labels = fixture.debugElement
      .queryAll(By.css('.sidebar__link'))
      .map((d) => (d.nativeElement as HTMLElement).textContent?.trim());
    expect(labels).toEqual(['Dashboard', 'Schedule', 'Jobs', 'Customers', 'Live map']);
  });

  it('includes Users for Admin', () => {
    const { fixture } = render('Admin');
    const labels = fixture.debugElement
      .queryAll(By.css('.sidebar__link'))
      .map((d) => (d.nativeElement as HTMLElement).textContent?.trim());
    expect(labels).toContain('Users');
  });

  it('hides the sidebar for FieldStaff and shows only the top bar', () => {
    const { fixture } = render('FieldStaff');
    expect(fixture.debugElement.query(By.css('.sidebar'))).toBeFalsy();
    expect(fixture.debugElement.query(By.css('.topbar'))).toBeTruthy();
  });

  it('clicking Sign out calls auth.logout()', async () => {
    const { fixture, auth } = render('Planner');
    const button = fixture.debugElement.query(By.css('.topbar__signout'));
    button.nativeElement.click();
    expect(auth.logout).toHaveBeenCalledOnce();
  });

  it('hamburger toggles the mobile drawer open state', () => {
    const { fixture } = render('Planner');
    const menu = fixture.debugElement.query(By.css('.topbar__menu'));
    expect(menu.attributes['aria-expanded']).toBe('false');
    menu.nativeElement.click();
    fixture.detectChanges();
    expect(menu.attributes['aria-expanded']).toBe('true');
    expect(fixture.debugElement.query(By.css('.sidebar--open'))).toBeTruthy();
    expect(fixture.debugElement.query(By.css('.scrim'))).toBeTruthy();
  });
});
