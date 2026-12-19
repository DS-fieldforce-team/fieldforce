import { HttpErrorResponse } from '@angular/common/http';
import { DecimalPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  numberAttribute,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { debounceTime, distinctUntilChanged, firstValueFrom } from 'rxjs';
import { CustomersApi } from '../../../core/api/customers.api';
import { CustomerDto, SiteDto } from '../../../core/api/models';
import { PagedResult } from '../../../core/api/paged';
import { SitesApi } from '../../../core/api/sites.api';
import { AsyncState, AsyncStateValue } from '../../../shared/async-state/async-state';
import { ConfirmDialogService } from '../../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';

const PAGE_SIZE = 20;

/** Sites of one customer — the entry point into the site form (S10). */
@Component({
  selector: 'app-sites-list',
  imports: [AsyncState, DecimalPipe, ReactiveFormsModule, RouterLink],
  templateUrl: './sites-list.html',
  styleUrl: './sites-list.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SitesList {
  readonly customerId = input.required({ transform: numberAttribute });

  private readonly sites = inject(SitesApi);
  private readonly customers = inject(CustomersApi);
  private readonly confirm = inject(ConfirmDialogService);
  private readonly snack = inject(SnackbarService);

  protected readonly search = signal('');
  protected readonly page = signal(1);
  protected readonly result = signal<PagedResult<SiteDto> | null>(null);
  protected readonly customer = signal<CustomerDto | null>(null);
  protected readonly state = signal<AsyncStateValue>('loading');

  protected readonly searchControl = new FormControl('', { nonNullable: true });

  protected readonly totalPages = computed(() => {
    const r = this.result();
    return r ? Math.max(1, Math.ceil(r.totalCount / r.pageSize)) : 1;
  });

  constructor() {
    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed(inject(DestroyRef)))
      .subscribe((value) => {
        this.page.set(1);
        this.search.set(value);
      });

    // Fetch whenever customerId / search / page change. The effect also fires on
    // the first pass after inputs are bound, so there is no separate initial call.
    effect(() => {
      const customerId = this.customerId();
      const search = this.search();
      const page = this.page();
      untracked(() => {
        void this.loadCustomer(customerId);
        void this.reload(customerId, search, page);
      });
    });
  }

  protected async askDelete(site: SiteDto): Promise<void> {
    const ok = await this.confirm.ask({
      title: `Delete site ${site.name}?`,
      message: 'This cannot be undone.',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    try {
      await firstValueFrom(this.sites.remove(site.id));
      this.snack.success('Site deleted');
      void this.reload(this.customerId(), this.search(), this.page());
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.error?.code === 'IN_USE') {
        this.snack.error('Cannot delete: the site has jobs.');
      } else {
        this.snack.error('Could not delete the site.');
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
    void this.reload(this.customerId(), this.search(), this.page());
  }

  private async loadCustomer(customerId: number): Promise<void> {
    if (this.customer()?.id === customerId) return;
    try {
      const customer = await firstValueFrom(this.customers.getById(customerId));
      this.customer.set(customer);
    } catch {
      /* breadcrumb simply falls back to the id */
    }
  }

  private async reload(customerId: number, search: string, page: number): Promise<void> {
    this.state.set('loading');
    try {
      const result = await firstValueFrom(
        this.sites.list({ customerId, search, page, pageSize: PAGE_SIZE }),
      );
      this.result.set(result);
      this.state.set(result.items.length === 0 ? 'empty' : 'ready');
    } catch {
      this.state.set('error');
    }
  }
}
