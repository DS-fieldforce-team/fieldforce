import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { SiteDto } from './models';
import { PagedResult } from './paged';
import { toQueryParams } from './query-params';
import { SiteInput, SitesApi, SitesQuery } from './sites.api';

/** The real /api/sites calls (docs/api-contract.md §Sites). */
@Injectable()
export class HttpSitesApi extends SitesApi {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiBaseUrl}/sites`;

  list(query: SitesQuery): Observable<PagedResult<SiteDto>> {
    return this.http.get<PagedResult<SiteDto>>(this.url, { params: toQueryParams(query) });
  }

  getById(id: number): Observable<SiteDto> {
    return this.http.get<SiteDto>(`${this.url}/${id}`);
  }

  create(input: SiteInput): Observable<SiteDto> {
    return this.http.post<SiteDto>(this.url, input);
  }

  update(id: number, input: SiteInput): Observable<SiteDto> {
    return this.http.put<SiteDto>(`${this.url}/${id}`, input);
  }

  /** 409 IN_USE when the site has jobs. */
  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }
}
