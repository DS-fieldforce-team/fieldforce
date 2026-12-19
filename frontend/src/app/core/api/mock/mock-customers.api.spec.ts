import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { CustomersApi } from '../customers.api';
import { MockCustomersApi } from './mock-customers.api';

describe('MockCustomersApi', () => {
  let api: CustomersApi;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [{ provide: CustomersApi, useClass: MockCustomersApi }],
    });
    api = TestBed.inject(CustomersApi);
  });

  it('list returns a paged envelope ordered by name', async () => {
    const page = await firstValueFrom(api.list({}));
    expect(page.items.length).toBeGreaterThan(0);
    expect(page.page).toBe(1);
    expect(page.pageSize).toBe(20);
    expect(page.totalCount).toBe(page.items.length);
    const names = page.items.map((c) => c.name);
    expect([...names].sort()).toEqual(names);
  });

  it('list filters by search across name and contactName', async () => {
    const page = await firstValueFrom(api.list({ search: 'Nishat' }));
    expect(page.items).toHaveLength(1);
    expect(page.items[0].name).toBe('Nishat Mills');
  });

  it('list paginates with page and pageSize', async () => {
    const first = await firstValueFrom(api.list({ page: 1, pageSize: 1 }));
    const second = await firstValueFrom(api.list({ page: 2, pageSize: 1 }));
    expect(first.items).toHaveLength(1);
    expect(second.items).toHaveLength(1);
    expect(first.items[0].id).not.toBe(second.items[0].id);
    expect(first.totalCount).toBe(second.totalCount);
  });

  it('getById returns sites[] for the customer', async () => {
    const customer = await firstValueFrom(api.getById(1));
    expect(customer.id).toBe(1);
    expect(customer.sites?.length).toBeGreaterThan(0);
    expect(customer.sites?.every((s) => s.customerId === 1)).toBe(true);
  });

  it('getById returns 404 when the customer is unknown', async () => {
    await expect(firstValueFrom(api.getById(999))).rejects.toMatchObject({
      status: 404,
      error: { code: 'NOT_FOUND' },
    });
  });

  it('create persists so the next list shows the new row', async () => {
    const created = await firstValueFrom(
      api.create({
        name: 'Zeta Corp',
        contactName: 'Z. Person',
        phone: '+92-300-9999999',
        email: 'z@zeta.test',
      }),
    );
    expect(created.id).toBeGreaterThan(0);
    const page = await firstValueFrom(api.list({ search: 'Zeta' }));
    expect(page.items).toHaveLength(1);
  });

  it('remove returns 409 IN_USE when a site of the customer has a job', async () => {
    await expect(firstValueFrom(api.remove(1))).rejects.toMatchObject({
      status: 409,
      error: { code: 'IN_USE' },
    });
  });
});
