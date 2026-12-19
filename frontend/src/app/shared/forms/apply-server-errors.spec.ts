import { FormControl, FormGroup, Validators } from '@angular/forms';
import { applyServerErrors, clearServerErrors } from './apply-server-errors';

describe('applyServerErrors', () => {
  function buildForm() {
    return new FormGroup({
      title: new FormControl('', { validators: [Validators.required], nonNullable: true }),
      email: new FormControl('', { nonNullable: true }),
    });
  }

  it('maps field messages onto the matching controls as server errors', () => {
    const form = buildForm();
    const banner = applyServerErrors(form, {
      errors: {
        title: ['Title is already in use.'],
        email: ['Enter a valid email.'],
      },
    });
    expect(form.get('title')?.errors?.['server']).toBe('Title is already in use.');
    expect(form.get('email')?.errors?.['server']).toBe('Enter a valid email.');
    expect(form.get('title')?.touched).toBe(true);
    expect(banner).toEqual([]);
  });

  it('returns messages for fields the form does not know about', () => {
    const form = buildForm();
    const banner = applyServerErrors(form, {
      errors: { nonField: ['Server is down for maintenance.'] },
    });
    expect(banner).toEqual(['Server is down for maintenance.']);
  });

  it('keeps existing client-side validation errors beside the server one', () => {
    const form = buildForm();
    form.get('title')?.markAsTouched();
    // `required` is still firing because title is empty.
    expect(form.get('title')?.errors?.['required']).toBe(true);
    applyServerErrors(form, { errors: { title: ['Already taken.'] } });
    expect(form.get('title')?.errors?.['required']).toBe(true);
    expect(form.get('title')?.errors?.['server']).toBe('Already taken.');
  });

  it('clears old server errors before applying new ones', () => {
    const form = buildForm();
    applyServerErrors(form, { errors: { email: ['Enter a valid email.'] } });
    applyServerErrors(form, { errors: { title: ['Required.'] } });
    expect(form.get('email')?.errors?.['server']).toBeUndefined();
    expect(form.get('title')?.errors?.['server']).toBe('Required.');
  });

  it('clearServerErrors removes only server keys, leaving client validators intact', () => {
    const form = buildForm();
    applyServerErrors(form, { errors: { title: ['bad'] } });
    clearServerErrors(form);
    expect(form.get('title')?.errors?.['server']).toBeUndefined();
    expect(form.get('title')?.errors?.['required']).toBe(true);
  });
});
