import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, Injectable, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import {
  MAT_DIALOG_DATA,
  MatDialog,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { firstValueFrom } from 'rxjs';
import { UserDto } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';

@Component({
  selector: 'app-reset-password-dialog',
  imports: [ReactiveFormsModule, MatDialogModule],
  templateUrl: './reset-password-dialog.html',
  styleUrl: './user-form.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ResetPasswordDialog {
  private readonly api = inject(UsersApi);
  private readonly ref = inject(MatDialogRef<ResetPasswordDialog, boolean>);
  protected readonly user = inject<UserDto>(MAT_DIALOG_DATA);

  protected readonly password = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.minLength(8)],
  });
  protected readonly submitting = signal(false);
  protected readonly error = signal<string | null>(null);

  protected cancel(): void {
    this.ref.close(false);
  }

  protected showError(): boolean {
    return this.password.touched && this.password.invalid;
  }

  protected async submit(): Promise<void> {
    this.password.markAsTouched();
    this.error.set(null);
    if (this.password.invalid || this.submitting()) return;
    this.submitting.set(true);
    try {
      await firstValueFrom(this.api.resetPassword(this.user.id, this.password.value));
      this.ref.close(true);
    } catch (e) {
      const detail =
        e instanceof HttpErrorResponse && typeof e.error?.detail === 'string'
          ? e.error.detail
          : 'Could not reset the password.';
      this.error.set(detail);
    } finally {
      this.submitting.set(false);
    }
  }
}

@Injectable({ providedIn: 'root' })
export class ResetPasswordDialogService {
  private readonly dialog = inject(MatDialog);

  async open(user: UserDto): Promise<boolean> {
    const ref = this.dialog.open<ResetPasswordDialog, UserDto, boolean>(ResetPasswordDialog, {
      data: user,
      width: '400px',
      autoFocus: 'dialog',
      restoreFocus: true,
    });
    const result = await firstValueFrom(ref.afterClosed());
    return result === true;
  }
}
