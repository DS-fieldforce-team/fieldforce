import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { Role, UserDto } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';
import { ConfirmDialogService } from '../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../shared/snackbar/snackbar.service';
import { ResetPasswordDialogService } from './reset-password-dialog';
import { UserFormService } from './user-form';
import { Users } from './users';

function user(partial: Partial<UserDto> & { id: number }): UserDto {
  return {
    fullName: `User ${partial.id}`,
    email: `u${partial.id}@x`,
    role: 'FieldStaff' as Role,
    isActive: true,
    ...partial,
  };
}

function page(items: UserDto[]) {
  return of({ items, page: 1, pageSize: 20, totalCount: items.length });
}

function setup(
  opts: {
    users?: UserDto[];
    updateError?: boolean;
    formResult?: UserDto | null;
    confirmResult?: boolean;
    resetResult?: boolean;
  } = {},
) {
  const api = {
    list: vi.fn().mockReturnValue(page(opts.users ?? [user({ id: 1 })])),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi
      .fn()
      .mockReturnValue(
        opts.updateError
          ? throwError(() => new HttpErrorResponse({ status: 400 }))
          : of(user({ id: 1, isActive: false })),
      ),
    resetPassword: vi.fn().mockReturnValue(of(void 0)),
  };
  const form = { open: vi.fn().mockResolvedValue(opts.formResult ?? null) };
  const reset = { open: vi.fn().mockResolvedValue(opts.resetResult ?? true) };
  const confirm = { ask: vi.fn().mockResolvedValue(opts.confirmResult ?? true) };
  const snack = { success: vi.fn(), error: vi.fn(), undoable: vi.fn() };

  TestBed.configureTestingModule({
    providers: [
      { provide: UsersApi, useValue: api },
      { provide: UserFormService, useValue: form },
      { provide: ResetPasswordDialogService, useValue: reset },
      { provide: ConfirmDialogService, useValue: confirm },
      { provide: SnackbarService, useValue: snack },
    ],
  });
  const fixture = TestBed.createComponent(Users);
  fixture.detectChanges();
  return { fixture, api, form, reset, confirm, snack };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  await fixture.whenStable();
  await fixture.whenStable();
  fixture.detectChanges();
}

interface Harness {
  state: () => string;
  openCreate: () => Promise<void>;
  openEdit: (u: UserDto) => Promise<void>;
  askDeactivate: (u: UserDto) => Promise<void>;
  resetPassword: (u: UserDto) => Promise<void>;
  onRoleChange: (v: string) => void;
  onActiveChange: (v: string) => void;
}

describe('Users', () => {
  it('loads the first page on init', async () => {
    const { fixture, api } = setup();
    await settle(fixture);
    expect(api.list).toHaveBeenCalledWith(
      expect.objectContaining({ page: 1, pageSize: 20, search: '' }),
    );
    expect((fixture.componentInstance as unknown as Harness).state()).toBe('ready');
  });

  it('role filter forwards to the API', async () => {
    const { fixture, api } = setup();
    await settle(fixture);
    api.list.mockClear();
    (fixture.componentInstance as unknown as Harness).onRoleChange('Admin');
    await settle(fixture);
    expect(api.list).toHaveBeenCalledWith(expect.objectContaining({ role: 'Admin' }));
  });

  it('active filter maps to the isActive query', async () => {
    const { fixture, api } = setup();
    await settle(fixture);
    api.list.mockClear();
    (fixture.componentInstance as unknown as Harness).onActiveChange('deactivated');
    await settle(fixture);
    expect(api.list).toHaveBeenCalledWith(expect.objectContaining({ isActive: false }));
  });

  it('openEdit refreshes the list with a success snackbar when a save returns', async () => {
    const { fixture, snack, api, form } = setup({
      formResult: user({ id: 7, fullName: 'Edited' }),
    });
    await settle(fixture);
    api.list.mockClear();
    await (fixture.componentInstance as unknown as Harness).openEdit(user({ id: 7 }));
    expect(form.open).toHaveBeenCalled();
    expect(snack.success).toHaveBeenCalledWith('Edited updated');
    expect(api.list).toHaveBeenCalled();
  });

  it('askDeactivate confirms and calls update with isActive=false', async () => {
    const existing = user({ id: 7, isActive: true });
    const { fixture, api, confirm, snack } = setup();
    await settle(fixture);
    await (fixture.componentInstance as unknown as Harness).askDeactivate(existing);
    expect(confirm.ask).toHaveBeenCalled();
    expect(api.update).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ isActive: false, role: 'FieldStaff' }),
    );
    expect(snack.success).toHaveBeenCalledWith('User deactivated.');
  });

  it('askDeactivate on a deactivated user calls update with isActive=true', async () => {
    const existing = user({ id: 9, isActive: false });
    const { fixture, api, snack } = setup();
    await settle(fixture);
    await (fixture.componentInstance as unknown as Harness).askDeactivate(existing);
    expect(api.update).toHaveBeenCalledWith(9, expect.objectContaining({ isActive: true }));
    expect(snack.success).toHaveBeenCalledWith('User reactivated.');
  });

  it('resetPassword opens the reset dialog and snacks success', async () => {
    const { fixture, reset, snack } = setup();
    await settle(fixture);
    await (fixture.componentInstance as unknown as Harness).resetPassword(user({ id: 1 }));
    expect(reset.open).toHaveBeenCalled();
    expect(snack.success).toHaveBeenCalledWith('Password reset.');
  });
});
