import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { AbstractControl, FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService, landingFor } from '../../core/auth.service';

/** What to tell the person for each way a password change can fail. */
export function changePasswordErrorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    const errors = (error.error as { errors?: Record<string, string[]> } | null)?.errors;
    const first = errors ? Object.values(errors)[0]?.[0] : undefined;
    if (error.status === 400 && first) return first;
    if (error.status === 429) return 'Too many attempts. Wait a minute and try again.';
    if (error.status === 0) return 'Cannot reach the server. Check your connection and try again.';
  }
  return 'Something went wrong. Try again.';
}

function sameAsNew(control: AbstractControl): { mismatch: true } | null {
  const group = control.parent;
  return group && control.value !== group.get('newPassword')?.value ? { mismatch: true } : null;
}

/** Change your own password. Also the first screen after an administrator set your password. */
@Component({
  selector: 'app-change-password',
  imports: [ReactiveFormsModule],
  templateUrl: './change-password.html',
  styleUrl: './change-password.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChangePassword {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly forced = this.auth.user()?.mustChangePassword === true;
  protected readonly form = inject(FormBuilder).nonNullable.group({
    currentPassword: ['', [Validators.required, Validators.maxLength(128)]],
    newPassword: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(72)]],
    confirm: ['', [Validators.required, sameAsNew]],
  });
  protected readonly submitting = signal(false);
  protected readonly showPasswords = signal(false);
  protected readonly error = signal<string | null>(null);

  protected shows(name: 'currentPassword' | 'newPassword' | 'confirm'): boolean {
    const control = this.form.controls[name];
    return control.touched && control.invalid;
  }

  protected async submit(): Promise<void> {
    this.form.controls.confirm.updateValueAndValidity();
    this.form.markAllAsTouched();
    if (this.form.invalid || this.submitting()) return;
    this.submitting.set(true);
    this.error.set(null);
    try {
      const { currentPassword, newPassword } = this.form.getRawValue();
      await this.auth.changePassword(currentPassword, newPassword);
      const user = this.auth.user();
      await this.router.navigateByUrl(user ? landingFor(user.role) : '/login');
    } catch (error) {
      this.error.set(changePasswordErrorMessage(error));
    } finally {
      this.submitting.set(false);
    }
  }

  protected async signOut(): Promise<void> {
    await this.auth.logout();
  }
}
