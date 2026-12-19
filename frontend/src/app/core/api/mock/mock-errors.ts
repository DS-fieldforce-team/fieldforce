import { HttpErrorResponse } from '@angular/common/http';
import { Observable, throwError } from 'rxjs';

/** Shape used by docs/technical-design §7 (ProblemDetails). */
export interface ProblemDetails {
  type: string;
  title: string;
  status: number;
  code: string;
  detail: string;
  errors?: Record<string, string[]>;
  // Extra fields some errors carry (e.g. CONCURRENT_MODIFICATION's `current`).
  [key: string]: unknown;
}

/**
 * An Observable that errors with an HttpErrorResponse carrying a ProblemDetails body.
 * Returns Observable<never> so it is assignable to any caller's Observable<T>.
 */
export function problem(
  status: number,
  code: string,
  detail: string,
  extra?: Record<string, unknown>,
): Observable<never> {
  const body: ProblemDetails = {
    type: `https://fieldforce/errors/${code.toLowerCase().replace(/_/g, '-')}`,
    title: code.replace(/_/g, ' ').toLowerCase(),
    status,
    code,
    detail,
    ...extra,
  };
  return throwError(
    () =>
      new HttpErrorResponse({
        error: body,
        status,
        statusText: body.title,
        url: '/api/mock',
      }),
  );
}
