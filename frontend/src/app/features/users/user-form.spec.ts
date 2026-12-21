import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { of, throwError } from 'rxjs';
import { Role, UserDto } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';
import { UserForm } from './user-form';

const EXISTING: UserDto = {
  id: 7,
  fullName: 'Usman Ali',
  email: 'usman@acme.test',
  role: 'FieldStaff' as Role,
  isActive: true,
};

function setup(
  opts: {
    editing?: UserDto;
    createError?: HttpErrorResponse;
    updateError?: HttpErrorResponse;
  } = {},
) {
  const api = {
    list: vi.fn(),
    getById: vi.fn(),
    create: vi
      .fn()
      .mockReturnValue(
        opts.createError ? throwError(() => opts.createError) : of({ ...EXISTING, id: 99 }),
      ),
    update: vi
      .fn()
      .mockReturnValue(
        opts.updateError
          ? throwError(() => opts.updateError)
          : of({ ...EXISTING, fullName: 'Edited' }),
      ),
    resetPassword: vi.fn(),
  };
  const ref = { close: vi.fn() } as unknown as MatDialogRef<UserForm, UserDto | null>;

  TestBed.configureTestingModule({
    providers: [
      { provide: UsersApi, useValue: api },
      { provide: MatDialogRef, useValue: ref },
      { provide: MAT_DIALOG_DATA, useValue: opts.editing },
    ],
  });
  const fixture = TestBed.createComponent(UserForm);
  fixture.detectChanges();
  return { fixture, api, ref };
}

interface Harness {
  form: {
    setValue: (v: unknown) => void;
    patchValue: (v: unknown) => void;
    controls: Record<string, { value: unknown; errors: Record<string, unknown> | null }>;
    invalid: boolean;
  };
  submit: () => Promise<void>;
  bannerErrors: () => string[];
}

describe('UserForm', () => {
  it('empty form blocks create', async () => {
    const { fixture, api } = setup();
    const comp = fixture.componentInstance as unknown as Harness;
    await comp.submit();
    expect(api.create).not.toHaveBeenCalled();
    expect(comp.form.invalid).toBe(true);
  });

  it('create sends fullName, email, role and password', async () => {
    const { fixture, api, ref } = setup();
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      fullName: 'Hira Khan',
      email: 'hira@acme.test',
      role: 'Planner',
      password: 'strong-one',
      isActive: true,
    });
    await comp.submit();
    expect(api.create).toHaveBeenCalledWith({
      fullName: 'Hira Khan',
      email: 'hira@acme.test',
      role: 'Planner',
      password: 'strong-one',
    });
    expect(ref.close).toHaveBeenCalled();
  });

  it('edit loads the user and sends update WITHOUT a password', async () => {
    const { fixture, api } = setup({ editing: EXISTING });
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.form.controls['fullName'].value).toBe('Usman Ali');
    expect(comp.form.controls['password'].value).toBe('');
    comp.form.patchValue({ fullName: 'Usman A.' });
    await comp.submit();
    expect(api.update).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ fullName: 'Usman A.', role: 'FieldStaff', isActive: true }),
    );
    const payload = api.update.mock.calls[0][1];
    expect('password' in payload).toBe(false);
  });

  it('edit respects the isActive toggle', async () => {
    const { fixture, api } = setup({ editing: EXISTING });
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.patchValue({ isActive: false });
    await comp.submit();
    expect(api.update).toHaveBeenCalledWith(7, expect.objectContaining({ isActive: false }));
  });

  it('rejects a bad email', async () => {
    const { fixture, api } = setup();
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      fullName: 'X',
      email: 'not-an-email',
      role: 'FieldStaff',
      password: 'strongpass',
      isActive: true,
    });
    await comp.submit();
    expect(api.create).not.toHaveBeenCalled();
    expect(comp.form.controls['email'].errors?.['email']).toBeTruthy();
  });

  it('refuses a too-short password on create', async () => {
    const { fixture, api } = setup();
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      fullName: 'X',
      email: 'x@y.z',
      role: 'FieldStaff',
      password: 'short',
      isActive: true,
    });
    await comp.submit();
    expect(api.create).not.toHaveBeenCalled();
    expect(comp.form.controls['password'].errors?.['minlength']).toBeTruthy();
  });

  it('maps a 400 ProblemDetails onto the form controls', async () => {
    const err = new HttpErrorResponse({
      status: 400,
      error: { errors: { email: ['Already in use.'] } },
    });
    const { fixture } = setup({ createError: err });
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      fullName: 'X',
      email: 'x@y.z',
      role: 'FieldStaff',
      password: 'strongpass',
      isActive: true,
    });
    await comp.submit();
    expect(comp.form.controls['email'].errors?.['server']).toBe('Already in use.');
  });
});
