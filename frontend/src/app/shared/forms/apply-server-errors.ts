import { AbstractControl, FormGroup } from '@angular/forms';
import { ProblemDetails } from '../../core/api/mock/mock-errors';

/**
 * Map a ProblemDetails `errors` object onto a reactive form's controls — see
 * ui-design-system §5.4. Messages for fields the form has are attached as
 * `{ server: <joined message> }` so templates can read
 * `control.errors?.['server']`. Messages for unknown field names are returned
 * so the caller can show them in a top-of-form banner.
 */
export function applyServerErrors(
  form: FormGroup,
  problem: Pick<ProblemDetails, 'errors'>,
): string[] {
  clearServerErrors(form);
  const banner: string[] = [];
  const errors = problem.errors ?? {};
  for (const [field, messages] of Object.entries(errors)) {
    if (messages.length === 0) continue;
    const message = messages.join(' ');
    const control = form.get(field);
    if (control) {
      control.setErrors({ ...(control.errors ?? {}), server: message });
      control.markAsTouched();
    } else {
      banner.push(message);
    }
  }
  return banner;
}

/** Strip any `server` errors a previous submit left behind (so stale messages don't linger). */
export function clearServerErrors(form: FormGroup): void {
  for (const control of allControls(form)) {
    if (control.errors?.['server']) {
      const { server: _server, ...rest } = control.errors;
      void _server;
      control.setErrors(Object.keys(rest).length > 0 ? rest : null);
    }
  }
}

function* allControls(group: FormGroup): Generator<AbstractControl> {
  for (const key of Object.keys(group.controls)) {
    const control = group.controls[key];
    yield control;
    if (control instanceof FormGroup) yield* allControls(control);
  }
}
