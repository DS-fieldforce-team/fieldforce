import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  Router,
  RouterStateSnapshot,
  provideRouter,
} from '@angular/router';
import { Route } from '@angular/router';
import { AuthService, CurrentUser, Role } from './auth.service';
import { guestGuard, homeGuard, OFFICE_ROLES, roleGuard, signedInGuard } from './guards';
import { routes } from '../app.routes';

/** Flatten the route tree so tests can look at leaf pages regardless of parent shells. */
function flattenPages(all: Route[]): Route[] {
  const result: Route[] = [];
  for (const route of all) {
    if (route.children) result.push(...flattenPages(route.children));
    else if (route.loadComponent) result.push(route);
  }
  return result;
}

function user(role: Role): CurrentUser {
  return { id: 1, fullName: 'T', email: 't@x.test', role, mustChangePassword: false };
}

describe('guards', () => {
  let auth: AuthService;
  let router: Router;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    auth = TestBed.inject(AuthService);
    router = TestBed.inject(Router);
  });

  const run = (guard: ReturnType<typeof roleGuard>) =>
    TestBed.runInInjectionContext(() =>
      guard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
    );
  const where = (result: unknown) => router.serializeUrl(result as ReturnType<Router['parseUrl']>);

  it('sends nobody-signed-in to the login page', () => {
    expect(where(run(roleGuard('Admin')))).toBe('/login');
  });

  it.each([
    ['Admin', ['Admin'], true],
    ['Planner', ['Admin'], '/dashboard'],
    ['FieldStaff', OFFICE_ROLES, '/field/today'],
    ['Planner', OFFICE_ROLES, true],
    ['FieldStaff', ['FieldStaff'], true],
    ['Admin', ['FieldStaff'], '/dashboard'],
  ] as const)('a %s on a route for %j gets %j', (role, allowed, expected) => {
    auth.user.set(user(role));
    const result = run(roleGuard(...allowed));
    expect(expected === true ? result : where(result)).toBe(expected);
  });

  it('sends a user who must change the password to the change-password page', () => {
    auth.user.set({ ...user('FieldStaff'), mustChangePassword: true });
    expect(where(run(roleGuard('FieldStaff')))).toBe('/change-password');
  });

  it('lets any signed-in user open a signedInGuard page, and nobody else', () => {
    expect(where(run(signedInGuard))).toBe('/login');
    auth.user.set({ ...user('FieldStaff'), mustChangePassword: true });
    expect(run(signedInGuard)).toBe(true);
  });

  it('keeps a signed-in user off the login page', () => {
    auth.user.set(user('FieldStaff'));
    expect(where(run(guestGuard))).toBe('/field/today');
    auth.user.set(null);
    expect(run(guestGuard)).toBe(true);
  });

  it('sends the bare address to the login page, or to the role start page', () => {
    expect(where(run(homeGuard))).toBe('/login');
    auth.user.set(user('Planner'));
    expect(where(run(homeGuard))).toBe('/dashboard');
    auth.user.set(user('FieldStaff'));
    expect(where(run(homeGuard))).toBe('/field/today');
    auth.user.set({ ...user('FieldStaff'), mustChangePassword: true });
    expect(where(run(homeGuard))).toBe('/change-password');
  });

  it('puts a guard on every page except the login page', () => {
    const pages = flattenPages(routes);
    expect(pages.length).toBeGreaterThanOrEqual(8);
    for (const page of pages) {
      if (page.path === 'login') continue;
      expect(page.canActivate?.length, `route "${page.path}" has no guard`).toBeGreaterThan(0);
    }
  });

  it('opens users only to Admin and My day only to FieldStaff', () => {
    const guardFor = (path: string) =>
      flattenPages(routes).find((route) => route.path === path)!.canActivate![0];
    auth.user.set(user('Planner'));
    expect(
      where(TestBed.runInInjectionContext(() => (guardFor('users') as never as () => unknown)())),
    ).toBe('/dashboard');
    auth.user.set(user('Admin'));
    expect(
      where(
        TestBed.runInInjectionContext(() => (guardFor('field/today') as never as () => unknown)()),
      ),
    ).toBe('/dashboard');
  });
});
