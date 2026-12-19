import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { of, throwError } from 'rxjs';
import { CustomerInput, CustomersApi } from '../../core/api/customers.api';
import { CustomerDto } from '../../core/api/models';
import { CustomerForm } from './customer-form';

function stubApi(overrides: Partial<CustomersApi> = {}) {
  return {
    list: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    ...overrides,
  } as unknown as CustomersApi;
}

function render(data?: CustomerDto, api = stubApi()) {
  const ref = { close: vi.fn() } as unknown as MatDialogRef<CustomerForm, CustomerDto | null>;
  TestBed.configureTestingModule({
    providers: [
      { provide: CustomersApi, useValue: api },
      { provide: MatDialogRef, useValue: ref },
      { provide: MAT_DIALOG_DATA, useValue: data },
    ],
  });
  const fixture = TestBed.createComponent(CustomerForm);
  fixture.detectChanges();
  return { fixture, ref, api };
}

const VALID: CustomerInput = {
  name: 'Acme Co',
  contactName: 'Jane Doe',
  phone: '03001234567',
  email: 'jane@acme.test',
};

describe('CustomerForm', () => {
  it('starts invalid and rejects empty submit', async () => {
    const { fixture, ref, api } = render();
    const comp = fixture.componentInstance as unknown as {
      form: { invalid: boolean };
      submit: () => Promise<void>;
    };
    expect(comp.form.invalid).toBe(true);
    await comp.submit();
    expect(api.create).not.toHaveBeenCalled();
    expect(ref.close).not.toHaveBeenCalled();
  });

  it('creates a new customer on submit', async () => {
    const created: CustomerDto = { id: 99, ...VALID };
    const api = stubApi({ create: vi.fn().mockReturnValue(of(created)) });
    const { fixture, ref } = render(undefined, api);
    const comp = fixture.componentInstance as unknown as {
      form: { setValue: (v: CustomerInput) => void };
      submit: () => Promise<void>;
    };
    comp.form.setValue(VALID);
    await comp.submit();
    expect(api.create).toHaveBeenCalledWith(VALID);
    expect(ref.close).toHaveBeenCalledWith(created);
  });

  it('calls update when editing', async () => {
    const existing: CustomerDto = { id: 7, ...VALID };
    const updated: CustomerDto = { ...existing, name: 'Renamed' };
    const api = stubApi({ update: vi.fn().mockReturnValue(of(updated)) });
    const { fixture, ref } = render(existing, api);
    const comp = fixture.componentInstance as unknown as {
      form: { patchValue: (v: Partial<CustomerInput>) => void };
      submit: () => Promise<void>;
    };
    comp.form.patchValue({ name: 'Renamed' });
    await comp.submit();
    expect(api.update).toHaveBeenCalledWith(7, { ...VALID, name: 'Renamed' });
    expect(ref.close).toHaveBeenCalledWith(updated);
  });

  it('maps a 400 ProblemDetails response onto the form', async () => {
    const error = new HttpErrorResponse({
      status: 400,
      error: { errors: { email: ['Already in use.'] } },
    });
    const api = stubApi({ create: vi.fn().mockReturnValue(throwError(() => error)) });
    const { fixture, ref } = render(undefined, api);
    const comp = fixture.componentInstance as unknown as {
      form: {
        setValue: (v: CustomerInput) => void;
        controls: { email: { errors: Record<string, unknown> | null } };
      };
      submit: () => Promise<void>;
    };
    comp.form.setValue(VALID);
    await comp.submit();
    expect(comp.form.controls.email.errors?.['server']).toBe('Already in use.');
    expect(ref.close).not.toHaveBeenCalled();
  });
});
