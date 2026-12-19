import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService, Role, landingFor } from './auth.service';

/** Where someone goes while their password is still the one an administrator chose. */
export const CHANGE_PASSWORD_URL = '/change-password';

/**
 * Only these roles may open the route. Nobody signed in goes to the login page; the wrong role
 * goes to its own landing page. This only hides pages: the API checks the role on every call.
 */
export function roleGuard(...allowed: Role[]): CanActivateFn {
  return () => {
    const user = inject(AuthService).user();
    const router = inject(Router);
    if (user === null) return router.parseUrl('/login');
    if (user.mustChangePassword) return router.parseUrl(CHANGE_PASSWORD_URL);
    return allowed.includes(user.role) ? true : router.parseUrl(landingFor(user.role));
  };
}

/** The login page is for people who are not signed in. */
export const guestGuard: CanActivateFn = () => {
  const user = inject(AuthService).user();
  return user === null ? true : inject(Router).parseUrl(landingFor(user.role));
};

/** The bare address: send people to their own start page, or to the login page. */
export const homeGuard: CanActivateFn = () => {
  const user = inject(AuthService).user();
  const router = inject(Router);
  if (user === null) return router.parseUrl('/login');
  return router.parseUrl(user.mustChangePassword ? CHANGE_PASSWORD_URL : landingFor(user.role));
};

/** Any signed-in user, whatever the role. Nobody signed in goes to the login page. */
export const signedInGuard: CanActivateFn = () =>
  inject(AuthService).user() === null ? inject(Router).parseUrl('/login') : true;

export const OFFICE_ROLES: Role[] = ['Admin', 'Planner'];
