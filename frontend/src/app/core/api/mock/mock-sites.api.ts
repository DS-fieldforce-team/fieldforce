import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { SiteDto } from '../models';
import { PagedResult, applyPaging } from '../paged';
import { SiteInput, SitesApi, SitesQuery } from '../sites.api';
import { problem } from './mock-errors';
import { MockStore } from './mock-store';

@Injectable()
export class MockSitesApi extends SitesApi {
  private readonly store = inject(MockStore);

  list(query: SitesQuery): Observable<PagedResult<SiteDto>> {
    const term = query.search?.trim().toLowerCase();
    const filtered = this.store.sites
      .filter((s) => (query.customerId ? s.customerId === query.customerId : true))
      .filter((s) =>
        term ? s.name.toLowerCase().includes(term) || s.address.toLowerCase().includes(term) : true,
      )
      .slice()
      .sort((a, b) => a.name.localeCompare(b.name) || a.id - b.id);
    return of(applyPaging(filtered, query));
  }

  getById(id: number): Observable<SiteDto> {
    const site = this.store.sites.find((s) => s.id === id);
    if (!site) return problem(404, 'NOT_FOUND', `Site ${id} not found`);
    return of({ ...site });
  }

  create(input: SiteInput): Observable<SiteDto> {
    const validation = validateCoords(input.latitude, input.longitude);
    if (validation) return validation;
    if (!this.store.customers.some((c) => c.id === input.customerId)) {
      return problem(400, 'VALIDATION_FAILED', 'Check the fields.', {
        errors: { customerId: ['Unknown customer.'] },
      });
    }
    const created: SiteDto = { id: this.store.newSiteId(), ...input };
    this.store.sites.push(created);
    return of({ ...created });
  }

  update(id: number, input: SiteInput): Observable<SiteDto> {
    const site = this.store.sites.find((s) => s.id === id);
    if (!site) return problem(404, 'NOT_FOUND', `Site ${id} not found`);
    const validation = validateCoords(input.latitude, input.longitude);
    if (validation) return validation;
    Object.assign(site, input);
    return of({ ...site });
  }

  remove(id: number): Observable<void> {
    const index = this.store.sites.findIndex((s) => s.id === id);
    if (index === -1) return problem(404, 'NOT_FOUND', `Site ${id} not found`);
    if (this.store.jobs.some((j) => j.site.id === id)) {
      return problem(409, 'IN_USE', 'Site has jobs.');
    }
    this.store.sites.splice(index, 1);
    return of(void 0);
  }
}

function validateCoords(latitude: number, longitude: number): Observable<never> | null {
  const errors: Record<string, string[]> = {};
  if (latitude < -90 || latitude > 90) errors['latitude'] = ['Must be between -90 and 90.'];
  if (longitude < -180 || longitude > 180) errors['longitude'] = ['Must be between -180 and 180.'];
  if (Object.keys(errors).length === 0) return null;
  return problem(400, 'VALIDATION_FAILED', 'Check the fields.', { errors });
}
