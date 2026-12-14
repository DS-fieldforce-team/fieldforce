import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { AuthService } from '../../core/auth.service';

/** Sign-in screen (S1). Real sign-in arrives with POST /auth/login. */
@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  templateUrl: './login.html',
  styleUrl: './login.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Login {
  protected readonly me = inject(AuthService).me;
  protected readonly form = inject(FormBuilder).nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', Validators.required],
  });
  protected readonly submitted = signal(false);
  protected readonly user = computed(() => (this.me.hasValue() ? this.me.value() : null));

  /** 401 still proves the API answered, so only other failures are errors. */
  protected readonly apiError = computed(() => {
    const error = this.me.error();
    if (!error || (error instanceof HttpErrorResponse && error.status === 401)) return null;
    return 'Cannot reach the server. Check that it is running, then retry.';
  });

  protected submit(): void {
    this.form.markAllAsTouched();
    this.submitted.set(this.form.valid);
  }
}
