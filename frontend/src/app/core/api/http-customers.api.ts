import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { CustomerInput, CustomersApi, CustomersQuery } from './customers.api';
import { CustomerDto } from './models';
import { PagedResult } from './paged';
import { toQueryParams } from './query-params';

/** The real /api/customers calls (docs/api-contract.md §Customers). Admin and Planner. */
@Injectable()
export class HttpCustomersApi extends CustomersApi {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiBaseUrl}/customers`;

  list(query: CustomersQuery): Observable<PagedResult<CustomerDto>> {
    return this.http.get<PagedResult<CustomerDto>>(this.url, { params: toQueryParams(query) });
  }

  /** One customer with its sites. */
  getById(id: number): Observable<CustomerDto> {
    return this.http.get<CustomerDto>(`${this.url}/${id}`);
  }

  create(input: CustomerInput): Observable<CustomerDto> {
    return this.http.post<CustomerDto>(this.url, input);
  }

  update(id: number, input: CustomerInput): Observable<CustomerDto> {
    return this.http.put<CustomerDto>(`${this.url}/${id}`, input);
  }

  /** 409 IN_USE when one of its sites has jobs. */
  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }
}
