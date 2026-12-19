import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { CustomersApi } from '../../../core/api/customers.api';
import { CustomerDto, SiteDto } from '../../../core/api/models';
import { SitesApi } from '../../../core/api/sites.api';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';
import { SiteForm } from './site-form';

const CUSTOMER: CustomerDto = {
  id: 1,
  name: 'Nishat Mills',
  contactName: '',
  phone: '',
  email: '',
};
const EXISTING: SiteDto = {
  id: 7,
  customerId: 1,
  name: 'Ferozepur Rd plant',
  address: '123 Lahore',
  latitude: 31.5,
  longitude: 74.4,
};

function setup(
  opts: {
    siteId?: number;
    create?: ReturnType<typeof vi.fn>;
    update?: ReturnType<typeof vi.fn>;
    getSite?: ReturnType<typeof vi.fn>;
  } = {},
) {
  const sites = {
    list: vi.fn(),
    getById: opts.getSite ?? vi.fn().mockReturnValue(of(EXISTING)),
    create: opts.create ?? vi.fn().mockReturnValue(of({ ...EXISTING, id: 99 })),
    update: opts.update ?? vi.fn().mockReturnValue(of(EXISTING)),
    remove: vi.fn(),
  };
  const customers = {
    list: vi.fn(),
    getById: vi.fn().mockReturnValue(of(CUSTOMER)),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
  };
  const snack = { success: vi.fn(), error: vi.fn(), undoable: vi.fn() };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: SitesApi, useValue: sites },
      { provide: CustomersApi, useValue: customers },
      { provide: SnackbarService, useValue: snack },
    ],
  });
  const fixture = TestBed.createComponent(SiteForm);
  fixture.componentRef.setInput('customerId', 1);
  if (opts.siteId !== undefined) fixture.componentRef.setInput('siteId', opts.siteId);
  fixture.detectChanges();
  return { fixture, sites, snack, router: TestBed.inject(Router) };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  await fixture.whenStable();
  fixture.detectChanges();
}

interface Harness {
  form: {
    setValue: (v: { name: string; address: string; latitude: number; longitude: number }) => void;
    patchValue: (v: Record<string, unknown>) => void;
    controls: {
      latitude: { value: number };
      longitude: { value: number };
      address: { errors: Record<string, unknown> | null };
    };
    invalid: boolean;
  };
  submit: () => Promise<void>;
  onPinMove: (c: { lat: number; lng: number }) => void;
}

describe('SiteForm', () => {
  it('rejects submit when required fields are empty', async () => {
    const { fixture, sites } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    // Clear name + address.
    comp.form.patchValue({ name: '', address: '' });
    await comp.submit();
    expect(sites.create).not.toHaveBeenCalled();
  });

  it('creates a new site on valid submit', async () => {
    const { fixture, sites, snack } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      name: 'New plant',
      address: '1 Street',
      latitude: 31.5,
      longitude: 74.4,
    });
    await comp.submit();
    expect(sites.create).toHaveBeenCalledWith({
      customerId: 1,
      name: 'New plant',
      address: '1 Street',
      latitude: 31.5,
      longitude: 74.4,
    });
    expect(snack.success).toHaveBeenCalledWith('Site Ferozepur Rd plant saved');
  });

  it('loads the site and calls update when editing', async () => {
    const { fixture, sites } = setup({ siteId: 7 });
    await settle(fixture);
    expect(sites.getById).toHaveBeenCalledWith(7);
    const comp = fixture.componentInstance as unknown as Harness;
    expect(comp.form.controls.latitude.value).toBe(31.5);
    await comp.submit();
    expect(sites.update).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ customerId: 1, name: EXISTING.name }),
    );
  });

  it('updates the form when the user clicks the map', async () => {
    const { fixture } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.onPinMove({ lat: 10, lng: 20 });
    expect(comp.form.controls.latitude.value).toBe(10);
    expect(comp.form.controls.longitude.value).toBe(20);
  });

  it('rejects out-of-range coordinates', async () => {
    const { fixture, sites } = setup();
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      name: 'OK',
      address: '1 Street',
      latitude: 200, // > 90
      longitude: 0,
    });
    await comp.submit();
    expect(sites.create).not.toHaveBeenCalled();
    expect(comp.form.invalid).toBe(true);
  });

  it('maps a 400 ProblemDetails onto the form fields', async () => {
    const error = new HttpErrorResponse({
      status: 400,
      error: { errors: { address: ['Too short.'] } },
    });
    const create = vi.fn().mockReturnValue(throwError(() => error));
    const { fixture } = setup({ create });
    await settle(fixture);
    const comp = fixture.componentInstance as unknown as Harness;
    comp.form.setValue({
      name: 'OK',
      address: 'X',
      latitude: 30,
      longitude: 70,
    });
    await comp.submit();
    expect(comp.form.controls.address.errors?.['server']).toBe('Too short.');
  });
});
