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
import { CustomersApi } from '../../core/api/customers.api';
import { CustomerDto } from '../../core/api/models';
import { ProblemDetails } from '../../core/api/mock/mock-errors';
import { applyServerErrors } from '../../shared/forms/apply-server-errors';

/**
 * Create / edit customer dialog. Pass an existing CustomerDto to edit; omit to
 * create. Resolves to the saved customer, or null on cancel.
 */
@Component({
  selector: 'app-customer-form',
  imports: [ReactiveFormsModule, MatDialogModule],
  templateUrl: './customer-form.html',
  styleUrl: './customer-form.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CustomerForm {
  private readonly api = inject(CustomersApi);
  private readonly ref = inject(MatDialogRef<CustomerForm, CustomerDto | null>);
  protected readonly editing = inject<CustomerDto | undefined>(MAT_DIALOG_DATA, {
    optional: true,
  }) as CustomerDto | undefined;

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(120)]],
    contactName: ['', [Validators.required, Validators.maxLength(120)]],
    phone: ['', [Validators.required, Validators.maxLength(32)]],
    email: ['', [Validators.required, Validators.email, Validators.maxLength(254)]],
  });
  protected readonly submitting = signal(false);
  protected readonly bannerErrors = signal<string[]>([]);

  constructor() {
    if (this.editing) {
      this.form.patchValue({
        name: this.editing.name,
        contactName: this.editing.contactName,
        phone: this.editing.phone,
        email: this.editing.email,
      });
    }
  }

  protected cancel(): void {
    this.ref.close(null);
  }

  protected showError(field: 'name' | 'contactName' | 'phone' | 'email'): boolean {
    const control = this.form.controls[field];
    return control.touched && control.invalid;
  }

  protected async submit(): Promise<void> {
    this.form.markAllAsTouched();
    this.bannerErrors.set([]);
    if (this.form.invalid || this.submitting()) return;
    this.submitting.set(true);
    try {
      const input = this.form.getRawValue();
      const saved = await firstValueFrom(
        this.editing ? this.api.update(this.editing.id, input) : this.api.create(input),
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

/** Open the customer form from any component; resolves to the saved customer or null. */
@Injectable({ providedIn: 'root' })
export class CustomerFormService {
  private readonly dialog = inject(MatDialog);

  async open(editing?: CustomerDto): Promise<CustomerDto | null> {
    const ref = this.dialog.open<CustomerForm, CustomerDto | undefined, CustomerDto | null>(
      CustomerForm,
      {
        data: editing,
        width: '480px',
        autoFocus: 'dialog',
        restoreFocus: true,
      },
    );
    const result = await firstValueFrom(ref.afterClosed());
    return result ?? null;
  }
}
