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
import { RouterLink } from '@angular/router';
import { debounceTime, distinctUntilChanged, firstValueFrom, skip } from 'rxjs';
import { CustomersApi } from '../../core/api/customers.api';
import { CustomerDto } from '../../core/api/models';
import { PagedResult } from '../../core/api/paged';
import { AsyncState, AsyncStateValue } from '../../shared/async-state/async-state';
import { ConfirmDialogService } from '../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../shared/snackbar/snackbar.service';
import { CustomerFormService } from './customer-form';

const PAGE_SIZE = 20;

/** Customers screen (S9) — docs/specification.md §7.1. Admin + Planner. */
@Component({
  selector: 'app-customers',
  imports: [AsyncState, ReactiveFormsModule, RouterLink],
  templateUrl: './customers.html',
  styleUrl: './customers.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Customers {
  private readonly api = inject(CustomersApi);
  private readonly formService = inject(CustomerFormService);
  private readonly confirm = inject(ConfirmDialogService);
  private readonly snack = inject(SnackbarService);

  protected readonly search = signal('');
  protected readonly page = signal(1);
  protected readonly result = signal<PagedResult<CustomerDto> | null>(null);
  protected readonly state = signal<AsyncStateValue>('loading');

  protected readonly searchControl = new FormControl('', { nonNullable: true });

  protected readonly totalPages = computed(() => {
    const r = this.result();
    return r ? Math.max(1, Math.ceil(r.totalCount / r.pageSize)) : 1;
  });

  constructor() {
    // Keep the form control and the search signal in sync (debounced).
    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed(inject(DestroyRef)))
      .subscribe((value) => this.search.set(value));

    // Refetch whenever search or page changes. Skip(1) keeps a single initial load.
    toObservable(computed(() => `${this.search()}|${this.page()}`))
      .pipe(skip(1), takeUntilDestroyed(inject(DestroyRef)))
      .subscribe(() => void this.reload());

    // When the search changes, jump back to page 1 so the user is not left on an empty page.
    toObservable(this.search)
      .pipe(skip(1), distinctUntilChanged(), takeUntilDestroyed(inject(DestroyRef)))
      .subscribe(() => this.page.set(1));

    void this.reload();
  }

  protected async openCreate(): Promise<void> {
    const saved = await this.formService.open();
    if (saved) {
      this.snack.success(`${saved.name} created`);
      void this.reload();
    }
  }

  protected async openEdit(customer: CustomerDto): Promise<void> {
    const saved = await this.formService.open(customer);
    if (saved) {
      this.snack.success(`${saved.name} updated`);
      void this.reload();
    }
  }

  protected async askDelete(customer: CustomerDto): Promise<void> {
    const ok = await this.confirm.ask({
      title: `Delete customer ${customer.name}?`,
      message: 'The customer and its unused sites will be removed. This cannot be undone.',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    try {
      await firstValueFrom(this.api.remove(customer.id));
      this.snack.success('Customer deleted');
      void this.reload();
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.error?.code === 'IN_USE') {
        this.snack.error('Cannot delete: a site of this customer has jobs.');
      } else {
        this.snack.error('Could not delete the customer.');
      }
    }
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
      const page = await firstValueFrom(
        this.api.list({ search: this.search(), page: this.page(), pageSize: PAGE_SIZE }),
      );
      this.result.set(page);
      this.state.set(page.items.length === 0 ? 'empty' : 'ready');
    } catch {
      this.state.set('error');
    }
  }
}
