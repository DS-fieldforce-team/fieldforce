import { Observable } from 'rxjs';
import { PageRequest, PagedResult } from './paged';
import { SiteDto } from './models';

export interface SitesQuery extends PageRequest {
  customerId?: number;
  search?: string;
}

export interface SiteInput {
  customerId: number;
  name: string;
  address: string;
  latitude: number;
  longitude: number;
}

/** /api/sites — docs/api-contract.md §Sites. Admin and Planner; FieldStaff only if a job is at the site. */
export abstract class SitesApi {
  abstract list(query: SitesQuery): Observable<PagedResult<SiteDto>>;
  abstract getById(id: number): Observable<SiteDto>;
  abstract create(input: SiteInput): Observable<SiteDto>;
  abstract update(id: number, input: SiteInput): Observable<SiteDto>;
  abstract remove(id: number): Observable<void>;
}
