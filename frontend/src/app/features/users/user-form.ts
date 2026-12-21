import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, Injectable, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import {
  MAT_DIALOG_DATA,
  MatDialog,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { firstValueFrom } from 'rxjs';
import { ProblemDetails } from '../../core/api/mock/mock-errors';
import { Role, UserDto } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';
import { applyServerErrors } from '../../shared/forms/apply-server-errors';

const ROLES: Role[] = ['Admin', 'Planner', 'FieldStaff'];

/**
 * Create / edit user dialog. Pass an existing UserDto to edit; omit to
 * create. Create needs a password; edit does not. Resolves to the saved
 * user, or null on cancel.
 */
@Component({
  selector: 'app-user-form',
  imports: [ReactiveFormsModule, MatDialogModule],
  templateUrl: './user-form.html',
  styleUrl: './user-form.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class UserForm {
  private readonly api = inject(UsersApi);
  private readonly ref = inject(MatDialogRef<UserForm, UserDto | null>);
  protected readonly editing = inject<UserDto | undefined>(MAT_DIALOG_DATA, {
    optional: true,
  }) as UserDto | undefined;

  protected readonly roles = ROLES;
  protected readonly submitting = signal(false);
  protected readonly bannerErrors = signal<string[]>([]);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    fullName: ['', [Validators.required, Validators.maxLength(120)]],
    email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
    role: ['FieldStaff' as Role, [Validators.required]],
    password: ['', this.editing ? [] : [Validators.required, Validators.minLength(8)]],
    isActive: [true],
  });

  constructor() {
    if (this.editing) {
      this.form.patchValue({
        fullName: this.editing.fullName,
        email: this.editing.email,
        role: this.editing.role,
        isActive: this.editing.isActive,
      });
    }
  }

  protected cancel(): void {
    this.ref.close(null);
  }

  protected showError(field: 'fullName' | 'email' | 'role' | 'password'): boolean {
    const control = this.form.controls[field];
    return control.touched && control.invalid;
  }

  protected async submit(): Promise<void> {
    this.form.markAllAsTouched();
    this.bannerErrors.set([]);
    if (this.form.invalid || this.submitting()) return;
    this.submitting.set(true);
    try {
      const v = this.form.getRawValue();
      const saved = await firstValueFrom(
        this.editing
          ? this.api.update(this.editing.id, {
              fullName: v.fullName,
              email: v.email,
              role: v.role,
              isActive: v.isActive,
            })
          : this.api.create({
              fullName: v.fullName,
              email: v.email,
              role: v.role,
              password: v.password,
            }),
      );
      this.ref.close(saved);
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 400) {
        const problem = (error.error ?? {}) as Pick<ProblemDetails, 'errors'>;
        this.bannerErrors.set(applyServerErrors(this.form, problem));
      } else {
        this.bannerErrors.set(['Something went wrong. Try again.']);
      }
    } finally {
      this.submitting.set(false);
    }
  }
}

@Injectable({ providedIn: 'root' })
export class UserFormService {
  private readonly dialog = inject(MatDialog);

  async open(editing?: UserDto): Promise<UserDto | null> {
    const ref = this.dialog.open<UserForm, UserDto | undefined, UserDto | null>(UserForm, {
      data: editing,
      width: '480px',
      autoFocus: 'dialog',
      restoreFocus: true,
    });
    const result = await firstValueFrom(ref.afterClosed());
    return result ?? null;
  }
}
