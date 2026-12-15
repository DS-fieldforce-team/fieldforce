import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';
import { AuthService } from './auth.service';

/**
 * A 401 on any call made while signed in means the session ended (logged out elsewhere, role
 * changed, deactivated, expired). Show "session expired" on the login page. The error still goes
 * on to the caller. Login itself answers 401 for a wrong password and is not a session ending:
 * nobody is signed in at that point, so nothing happens here.
 */
export const sessionInterceptor: HttpInterceptorFn = (request, next) => {
  const auth = inject(AuthService);
  return next(request).pipe(
    catchError((error: unknown) => {
      if (error instanceof HttpErrorResponse && error.status === 401 && auth.user() !== null) {
        auth.expire();
      }
      return throwError(() => error);
    }),
  );
};
