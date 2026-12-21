import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { of } from 'rxjs';
import { UserDto } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';
import { ResetPasswordDialog } from './reset-password-dialog';

const USER: UserDto = {
  id: 7,
  fullName: 'Usman Ali',
  email: 'u@x',
  role: 'FieldStaff',
  isActive: true,
};

function setup() {
  const api = {
    list: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    resetPassword: vi.fn().mockReturnValue(of(void 0)),
  };
  const ref = { close: vi.fn() } as unknown as MatDialogRef<ResetPasswordDialog, boolean>;

  TestBed.configureTestingModule({
    providers: [
      { provide: UsersApi, useValue: api },
      { provide: MatDialogRef, useValue: ref },
      { provide: MAT_DIALOG_DATA, useValue: USER },
    ],
  });
  const fixture = TestBed.createComponent(ResetPasswordDialog);
  fixture.detectChanges();
  return { fixture, api, ref };
}

interface Harness {
  password: { setValue: (v: string) => void };
  submit: () => Promise<void>;
}

describe('ResetPasswordDialog', () => {
  it('refuses a short password', async () => {
    const { fixture, api } = setup();
    const comp = fixture.componentInstance as unknown as Harness;
    comp.password.setValue('short');
    await comp.submit();
    expect(api.resetPassword).not.toHaveBeenCalled();
  });

  it('calls resetPassword with the chosen password and closes true', async () => {
    const { fixture, api, ref } = setup();
    const comp = fixture.componentInstance as unknown as Harness;
    comp.password.setValue('strongpass');
    await comp.submit();
    expect(api.resetPassword).toHaveBeenCalledWith(7, 'strongpass');
    expect(ref.close).toHaveBeenCalledWith(true);
  });
});
