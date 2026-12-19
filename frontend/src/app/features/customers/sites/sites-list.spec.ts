import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { CustomersApi } from '../../../core/api/customers.api';
import { CustomerDto, SiteDto } from '../../../core/api/models';
import { PagedResult } from '../../../core/api/paged';
import { SitesApi } from '../../../core/api/sites.api';
import { ConfirmDialogService } from '../../../shared/confirm-dialog/confirm-dialog';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';
import { SitesList } from './sites-list';

const SAMPLE: SiteDto[] = [
  {
    id: 1,
    customerId: 1,
    name: 'Ferozepur Rd plant',
    address: '123 Lahore',
    latitude: 31.47,
    longitude: 74.38,
  },
  {
    id: 2,
    customerId: 1,
    name: 'Warehouse',
    address: '45 Kot Lakhpat',
    latitude: 31.4,
    longitude: 74.3,
  },
];

function page(items: SiteDto[], total = items.length): PagedResult<SiteDto> {
  return { items, page: 1, pageSize: 20, totalCount: total };
}

function setup(
  opts: {
    list?: ReturnType<typeof vi.fn>;
    remove?: ReturnType<typeof vi.fn>;
    confirm?: boolean;
  } = {},
) {
  const sites = {
    list: opts.list ?? vi.fn().mockReturnValue(of(page(SAMPLE))),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: opts.remove ?? vi.fn().mockReturnValue(of(void 0)),
  };
  const customer: CustomerDto = {
    id: 1,
    name: 'Nishat Mills',
    contactName: '',
    phone: '',
    email: '',
  };
  const customers = {
    list: vi.fn(),
    getById: vi.fn().mockReturnValue(of(customer)),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
  };
  const snack = { success: vi.fn(), error: vi.fn(), undoable: vi.fn() };
  const confirm = { ask: vi.fn().mockResolvedValue(opts.confirm ?? true) };

  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: SitesApi, useValue: sites },
      { provide: CustomersApi, useValue: customers },
      { provide: SnackbarService, useValue: snack },
      { provide: ConfirmDialogService, useValue: confirm },
    ],
  });
  const fixture = TestBed.createComponent(SitesList);
  fixture.componentRef.setInput('customerId', 1);
  fixture.detectChanges();
  return { fixture, sites, customers, snack, confirm };
}

async function settle(fixture: ReturnType<typeof setup>['fixture']) {
  await fixture.whenStable();
  fixture.detectChanges();
}

describe('SitesList', () => {
  it('renders a row per site under the customer breadcrumb', async () => {
    const { fixture, sites } = setup();
    await settle(fixture);
    expect(sites.list).toHaveBeenCalledWith({
      customerId: 1,
      search: '',
      page: 1,
      pageSize: 20,
    });
    expect(fixture.nativeElement.textContent).toContain('Nishat Mills');
    expect(fixture.debugElement.queryAll(By.css('tbody tr'))).toHaveLength(2);
  });

  it('shows the empty state when the customer has no sites', async () => {
    const list = vi.fn().mockReturnValue(of(page([], 0)));
    const { fixture } = setup({ list });
    await settle(fixture);
    expect(fixture.nativeElement.textContent).toContain('No sites yet for this customer.');
  });

  it('deletes after confirm and reloads the list', async () => {
    const { fixture, sites, snack, confirm } = setup();
    await settle(fixture);
    fixture.debugElement.query(By.css('.action--delete')).nativeElement.click();
    await settle(fixture);
    expect(confirm.ask).toHaveBeenCalledOnce();
    expect(sites.remove).toHaveBeenCalledWith(1);
    expect(snack.success).toHaveBeenCalledWith('Site deleted');
  });

  it('shows the IN_USE snackbar on a 409', async () => {
    const remove = vi.fn().mockReturnValue(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { code: 'IN_USE', detail: 'Site has jobs' },
          }),
      ),
    );
    const { fixture, snack } = setup({ remove });
    await settle(fixture);
    fixture.debugElement.query(By.css('.action--delete')).nativeElement.click();
    await settle(fixture);
    expect(snack.error).toHaveBeenCalledWith('Cannot delete: the site has jobs.');
  });
});
