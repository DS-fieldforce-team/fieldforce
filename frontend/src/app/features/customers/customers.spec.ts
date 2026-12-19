import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { CustomersApi, CustomersQuery } from '../../core/api/customers.api';
import { CustomerDto } from '../../core/api/models';
import { PagedResult } from '../../core/api/paged';
import { ConfirmDialogService } from '../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../shared/snackbar/snackbar.service';
import { CustomerFormService } from './customer-form';
import { Customers } from './customers';

function page(items: CustomerDto[], total = items.length, pageNum = 1): PagedResult<CustomerDto> {
  return { items, page: pageNum, pageSize: 20, totalCount: total };
}

const SAMPLE: CustomerDto[] = [
  { id: 1, name: 'Nishat Mills', contactName: 'A', phone: '1', email: 'a@n.test' },
  { id: 2, name: 'DHA', contactName: 'B', phone: '2', email: 'b@d.test' },
];

function setup(
  opts: {
    list?: ReturnType<typeof vi.fn>;
    remove?: ReturnType<typeof vi.fn>;
    confirm?: boolean;
    formResult?: CustomerDto | null;
  } = {},
) {
  const api = {
    list:
      opts.list ??
      vi
        .fn()
        .mockImplementation((q: CustomersQuery) =>
          of(
            page(
              q.search
                ? SAMPLE.filter((c) => c.name.toLowerCase().includes(q.search!.toLowerCase()))
                : SAMPLE,
            ),
          ),
        ),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: opts.remove ?? vi.fn().mockReturnValue(of(void 0)),
  };
  const snack = {
    success: vi.fn(),
    error: vi.fn(),
    undoable: vi.fn(),
  };
  const confirm = { ask: vi.fn().mockResolvedValue(opts.confirm ?? true) };
  const formService = { open: vi.fn().mockResolvedValue(opts.formResult ?? null) };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: CustomersApi, useValue: api },
      { provide: SnackbarService, useValue: snack },
      { provide: ConfirmDialogService, useValue: confirm },
      { provide: CustomerFormService, useValue: formService },
    ],
  });
  const fixture = TestBed.createComponent(Customers);
  fixture.detectChanges();
  return { fixture, api, snack, confirm, formService };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  await fixture.whenStable();
  fixture.detectChanges();
}

describe('Customers', () => {
  it('loads the list on init and renders a row per customer', async () => {
    const { fixture, api } = setup();
    await settle(fixture);
    expect(api.list).toHaveBeenCalledWith({ search: '', page: 1, pageSize: 20 });
    const rows = fixture.debugElement.queryAll(By.css('tbody tr'));
    expect(rows).toHaveLength(2);
    expect(rows[0].nativeElement.textContent).toContain('Nishat Mills');
  });

  it('shows the empty state when the list is empty', async () => {
    const api = vi.fn().mockReturnValue(of(page([], 0)));
    const { fixture } = setup({ list: api });
    await settle(fixture);
    expect(fixture.nativeElement.textContent).toContain('No customers match your search.');
  });

  it('shows the error state when the fetch fails', async () => {
    const api = vi.fn().mockReturnValue(throwError(() => new Error('boom')));
    const { fixture } = setup({ list: api });
    await settle(fixture);
    expect(fixture.nativeElement.textContent).toContain('Could not load customers.');
  });

  it('deletes after confirmation and shows a success snackbar', async () => {
    const { fixture, api, snack, confirm } = setup();
    await settle(fixture);
    const deleteBtn = fixture.debugElement.query(By.css('.action--delete'));
    deleteBtn.nativeElement.click();
    await settle(fixture);
    expect(confirm.ask).toHaveBeenCalledOnce();
    expect(api.remove).toHaveBeenCalledWith(1);
    expect(snack.success).toHaveBeenCalledWith('Customer deleted');
  });

  it('skips the delete when the user cancels the confirm dialog', async () => {
    const { fixture, api, confirm } = setup({ confirm: false });
    await settle(fixture);
    fixture.debugElement.query(By.css('.action--delete')).nativeElement.click();
    await settle(fixture);
    expect(confirm.ask).toHaveBeenCalledOnce();
    expect(api.remove).not.toHaveBeenCalled();
  });

  it('shows the IN_USE message on a 409 remove response', async () => {
    const remove = vi.fn().mockReturnValue(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { code: 'IN_USE', detail: 'Customer has sites with jobs' },
          }),
      ),
    );
    const { fixture, snack } = setup({ remove });
    await settle(fixture);
    fixture.debugElement.query(By.css('.action--delete')).nativeElement.click();
    await settle(fixture);
    expect(snack.error).toHaveBeenCalledWith('Cannot delete: a site of this customer has jobs.');
  });

  it('gives each row a Sites link that goes to the customer sub-route', async () => {
    const { fixture } = setup();
    await settle(fixture);
    const sitesLink = fixture.debugElement.query(By.css('tbody tr .action[href*="/sites"]'));
    expect(sitesLink).toBeTruthy();
    expect(sitesLink.nativeElement.getAttribute('href')).toBe('/customers/1/sites');
  });

  it('opens the form when the + New customer button is clicked', async () => {
    const created: CustomerDto = {
      id: 9,
      name: 'X',
      contactName: 'Y',
      phone: '1',
      email: 'x@y.test',
    };
    const { fixture, formService, snack, api } = setup({ formResult: created });
    await settle(fixture);
    fixture.debugElement.query(By.css('.page__primary')).nativeElement.click();
    await settle(fixture);
    expect(formService.open).toHaveBeenCalledOnce();
    expect(snack.success).toHaveBeenCalledWith('X created');
    expect(api.list).toHaveBeenCalledTimes(2); // initial + reload after create
  });
});
