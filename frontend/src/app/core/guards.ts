import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService, Role, landingFor } from './auth.service';

/**
 * Only these roles may open the route. Nobody signed in goes to the login page; the wrong role
 * goes to its own landing page. This only hides pages: the API checks the role on every call.
 */
export function roleGuard(...allowed: Role[]): CanActivateFn {
  return () => {
    const user = inject(AuthService).user();
    const router = inject(Router);
    if (user === null) return router.parseUrl('/login');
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
  return inject(Router).parseUrl(user === null ? '/login' : landingFor(user.role));
};

export const OFFICE_ROLES: Role[] = ['Admin', 'Planner'];
