import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AppVersionService } from '../../core/app-version.service';
import { AuthService, landingFor } from '../../core/auth.service';

/** What to tell the person for each way a sign-in can fail. */
export function loginErrorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 401) return 'Email or password is incorrect.';
    if (error.status === 429) return 'Too many attempts. Wait a minute and try again.';
    if (error.status === 400)
      return 'The server refused this request. Reload the page and try again.';
    if (error.status === 0) return 'Cannot reach the server. Check your connection and try again.';
  }
  return 'Something went wrong. Try again.';
}

/** Sign-in screen (S1). */
@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  protected readonly version = inject(AppVersionService).version;

  protected readonly sessionExpired = this.auth.sessionExpired;
  protected readonly form = inject(FormBuilder).nonNullable.group({
    email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
    password: ['', [Validators.required, Validators.maxLength(128)]],
  });
  protected readonly submitting = signal(false);
  protected readonly showPassword = signal(false);
  protected readonly error = signal<string | null>(null);

  protected showEmailError(): boolean {
    return this.form.controls.email.touched && this.form.controls.email.invalid;
  }

  protected showPasswordError(): boolean {
    return this.form.controls.password.touched && this.form.controls.password.invalid;
  }

  protected async submit(): Promise<void> {
    this.form.markAllAsTouched();
    if (this.form.invalid || this.submitting()) return;
    this.submitting.set(true);
    this.error.set(null);
    try {
      const { email, password } = this.form.getRawValue();
      const user = await this.auth.login(email, password);
      await this.router.navigateByUrl(landingFor(user.role));
    } catch (error) {
      this.error.set(loginErrorMessage(error));
    } finally {
      this.submitting.set(false);
    }
  }
}
