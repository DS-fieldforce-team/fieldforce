import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { CustomerDto } from '../models';
import { PagedResult, applyPaging } from '../paged';
import { CustomerInput, CustomersApi, CustomersQuery } from '../customers.api';
import { problem } from './mock-errors';
import { MockStore } from './mock-store';

@Injectable()
export class MockCustomersApi extends CustomersApi {
  private readonly store = inject(MockStore);

  list(query: CustomersQuery): Observable<PagedResult<CustomerDto>> {
    const term = query.search?.trim().toLowerCase();
    const filtered = this.store.customers
      .filter((c) =>
        term
          ? c.name.toLowerCase().includes(term) || c.contactName.toLowerCase().includes(term)
          : true,
      )
      .map((c) => this.withoutSites(c))
      .sort((a, b) => a.name.localeCompare(b.name) || a.id - b.id);
    return of(applyPaging(filtered, query));
  }

  getById(id: number): Observable<CustomerDto> {
    const customer = this.store.customers.find((c) => c.id === id);
    if (!customer) return problem(404, 'NOT_FOUND', `Customer ${id} not found`);
    const sites = this.store.sites.filter((s) => s.customerId === id).map((s) => ({ ...s }));
    return of({ ...customer, sites });
  }

  create(input: CustomerInput): Observable<CustomerDto> {
    const created: CustomerDto = { id: this.store.newCustomerId(), ...input };
    this.store.customers.push(created);
    return of(this.withoutSites(created));
  }

  update(id: number, input: CustomerInput): Observable<CustomerDto> {
    const customer = this.store.customers.find((c) => c.id === id);
    if (!customer) return problem(404, 'NOT_FOUND', `Customer ${id} not found`);
    Object.assign(customer, input);
    return of(this.withoutSites(customer));
  }

  remove(id: number): Observable<void> {
    const index = this.store.customers.findIndex((c) => c.id === id);
    if (index === -1) return problem(404, 'NOT_FOUND', `Customer ${id} not found`);
    const customerSiteIds = this.store.sites.filter((s) => s.customerId === id).map((s) => s.id);
    const siteHasJobs = this.store.jobs.some((j) => customerSiteIds.includes(j.site.id));
    if (siteHasJobs) return problem(409, 'IN_USE', 'A site of this customer has jobs.');
    // Unused sites are deleted along with the customer per the API contract.
    for (let i = this.store.sites.length - 1; i >= 0; i--) {
      if (this.store.sites[i].customerId === id) this.store.sites.splice(i, 1);
    }
    this.store.customers.splice(index, 1);
    return of(void 0);
  }

  private withoutSites(customer: CustomerDto): CustomerDto {
    return {
      id: customer.id,
      name: customer.name,
      contactName: customer.contactName,
      phone: customer.phone,
      email: customer.email,
    };
  }
}
