import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  numberAttribute,
  signal,
  untracked,
} from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { CustomersApi } from '../../../core/api/customers.api';
import { CustomerDto, SiteDto } from '../../../core/api/models';
import { ProblemDetails } from '../../../core/api/mock/mock-errors';
import { SiteInput, SitesApi } from '../../../core/api/sites.api';
import { applyServerErrors } from '../../../shared/forms/apply-server-errors';
import { MapPin } from '../../../shared/map-pin/map-pin';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';

/** Create / edit site page (S10) — docs/diagrams/wireframes/10-site-form-map-pin.png. */
@Component({
  selector: 'app-site-form',
  imports: [ReactiveFormsModule, RouterLink, MapPin],
  templateUrl: './site-form.html',
  styleUrl: './site-form.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SiteForm {
  readonly customerId = input.required({ transform: numberAttribute });
  readonly siteId = input<number | null, string | undefined>(null, {
    transform: (v) => (v === undefined ? null : Number(v)),
  });

  private readonly sites = inject(SitesApi);
  private readonly customers = inject(CustomersApi);
  private readonly router = inject(Router);
  private readonly snack = inject(SnackbarService);

  protected readonly customer = signal<CustomerDto | null>(null);
  protected readonly submitting = signal(false);
  protected readonly bannerErrors = signal<string[]>([]);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(120)]],
    address: ['', [Validators.required, Validators.maxLength(255)]],
    latitude: [31.47, [Validators.required, Validators.min(-90), Validators.max(90)]],
    longitude: [74.38, [Validators.required, Validators.min(-180), Validators.max(180)]],
  });

  /** Pin coordinates, derived from the form so typing or pinning both update it. */
  protected readonly pinCoords = computed(() => {
    const lat = this.form.controls.latitude.value;
    const lng = this.form.controls.longitude.value;
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;
    if (lat < -90 || lat > 90 || lng < -180 || lng > 180) return null;
    return { lat, lng };
  });

  protected readonly editing = computed(() => this.siteId() !== null);
  protected readonly cancelLink = computed(() => ['/customers', this.customerId(), 'sites']);

  constructor() {
    // Load the customer and (when editing) the site once inputs are bound.
    effect(() => {
      const customerId = this.customerId();
      const siteId = this.siteId();
      untracked(() => {
        void this.loadCustomer(customerId);
        if (siteId !== null) void this.loadSite(siteId);
      });
    });
  }

  protected onPinMove(coords: { lat: number; lng: number }): void {
    this.form.patchValue({ latitude: coords.lat, longitude: coords.lng });
    this.form.controls.latitude.markAsTouched();
    this.form.controls.longitude.markAsTouched();
  }

  protected showError(field: 'name' | 'address' | 'latitude' | 'longitude'): boolean {
    const control = this.form.controls[field];
    return control.touched && control.invalid;
  }

  protected async submit(): Promise<void> {
    this.form.markAllAsTouched();
    this.bannerErrors.set([]);
    if (this.form.invalid || this.submitting()) return;
    this.submitting.set(true);
    try {
      const input: SiteInput = {
        customerId: this.customerId(),
        ...this.form.getRawValue(),
      };
      const sid = this.siteId();
      const saved = sid
        ? await firstValueFrom(this.sites.update(sid, input))
        : await firstValueFrom(this.sites.create(input));
      this.snack.success(`Site ${saved.name} saved`);
      await this.router.navigate(['/customers', this.customerId(), 'sites']);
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

  private async loadCustomer(customerId: number): Promise<void> {
    if (this.customer()?.id === customerId) return;
    try {
      const customer = await firstValueFrom(this.customers.getById(customerId));
      this.customer.set(customer);
    } catch {
      /* breadcrumb falls back to the id */
    }
  }

  private async loadSite(id: number): Promise<void> {
    try {
      const site: SiteDto = await firstValueFrom(this.sites.getById(id));
      this.form.patchValue({
        name: site.name,
        address: site.address,
        latitude: site.latitude,
        longitude: site.longitude,
      });
    } catch {
      this.snack.error('Could not load the site.');
    }
  }
}
