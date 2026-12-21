import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { debounceTime, distinctUntilChanged, firstValueFrom, skip } from 'rxjs';
import { Role, UserDto } from '../../core/api/models';
import { PagedResult } from '../../core/api/paged';
import { UsersApi } from '../../core/api/users.api';
import { AsyncState, AsyncStateValue } from '../../shared/async-state/async-state';
import { ConfirmDialogService } from '../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../shared/snackbar/snackbar.service';
import { ResetPasswordDialogService } from './reset-password-dialog';
import { UserFormService } from './user-form';

const PAGE_SIZE = 20;
const ROLES: Role[] = ['Admin', 'Planner', 'FieldStaff'];
type ActiveFilter = 'all' | 'active' | 'deactivated';

/** Users screen — docs/specification.md §7. Admin only. */
@Component({
  selector: 'app-users',
  imports: [AsyncState, ReactiveFormsModule],
  templateUrl: './users.html',
  styleUrl: './users.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Users {
  private readonly api = inject(UsersApi);
  private readonly formService = inject(UserFormService);
  private readonly resetService = inject(ResetPasswordDialogService);
  private readonly confirm = inject(ConfirmDialogService);
  private readonly snack = inject(SnackbarService);

  protected readonly roles = ROLES;
  protected readonly search = signal('');
  protected readonly role = signal<Role | ''>('');
  protected readonly active = signal<ActiveFilter>('all');
  protected readonly page = signal(1);

  protected readonly result = signal<PagedResult<UserDto> | null>(null);
  protected readonly state = signal<AsyncStateValue>('loading');

  protected readonly searchControl = new FormControl('', { nonNullable: true });

  protected readonly totalPages = computed(() => {
    const r = this.result();
    return r ? Math.max(1, Math.ceil(r.totalCount / r.pageSize)) : 1;
  });

  constructor() {
    const destroyRef = inject(DestroyRef);
    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed(destroyRef))
      .subscribe((value) => this.search.set(value));

    // Any filter change refetches.
    toObservable(computed(() => `${this.search()}|${this.role()}|${this.active()}|${this.page()}`))
      .pipe(skip(1), takeUntilDestroyed(destroyRef))
      .subscribe(() => void this.reload());

    // Changing any filter but page jumps to page 1.
    toObservable(computed(() => `${this.search()}|${this.role()}|${this.active()}`))
      .pipe(skip(1), distinctUntilChanged(), takeUntilDestroyed(destroyRef))
      .subscribe(() => this.page.set(1));

    void this.reload();
  }

  protected onRoleChange(value: string): void {
    this.role.set((value as Role) || '');
  }

  protected onActiveChange(value: string): void {
    this.active.set((value as ActiveFilter) ?? 'all');
  }

  protected async openCreate(): Promise<void> {
    const saved = await this.formService.open();
    if (saved) {
      this.snack.success(`${saved.fullName} created`);
      void this.reload();
    }
  }

  protected async openEdit(user: UserDto): Promise<void> {
    const saved = await this.formService.open(user);
    if (saved) {
      this.snack.success(`${saved.fullName} updated`);
      void this.reload();
    }
  }

  protected async askDeactivate(user: UserDto): Promise<void> {
    const wantsOn = !user.isActive;
    const ok = await this.confirm.ask({
      title: wantsOn ? `Reactivate ${user.fullName}?` : `Deactivate ${user.fullName}?`,
      message: wantsOn
        ? 'The user will be able to sign in again.'
        : 'The user will not be able to sign in. Their jobs and history are kept.',
      confirmLabel: wantsOn ? 'Reactivate' : 'Deactivate',
      danger: !wantsOn,
    });
    if (!ok) return;
    try {
      await firstValueFrom(
        this.api.update(user.id, {
          fullName: user.fullName,
          email: user.email,
          role: user.role,
          isActive: wantsOn,
        }),
      );
      this.snack.success(wantsOn ? 'User reactivated.' : 'User deactivated.');
      void this.reload();
    } catch (error) {
      const detail =
        error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
          ? error.error.detail
          : 'Could not update the user.';
      this.snack.error(detail);
    }
  }

  protected async resetPassword(user: UserDto): Promise<void> {
    const ok = await this.resetService.open(user);
    if (ok) this.snack.success('Password reset.');
  }

  protected prevPage(): void {
    this.page.update((p) => Math.max(1, p - 1));
  }

  protected nextPage(): void {
    this.page.update((p) => Math.min(this.totalPages(), p + 1));
  }

  protected retry(): void {
    void this.reload();
  }

  private async reload(): Promise<void> {
    this.state.set('loading');
    try {
      const isActive = this.active() === 'all' ? undefined : this.active() === 'active';
      const roleFilter = this.role() || undefined;
      const page = await firstValueFrom(
        this.api.list({
          search: this.search(),
          role: roleFilter,
          isActive,
          page: this.page(),
          pageSize: PAGE_SIZE,
        }),
      );
      this.result.set(page);
      this.state.set(page.items.length === 0 ? 'empty' : 'ready');
    } catch {
      this.state.set('error');
    }
  }
}
