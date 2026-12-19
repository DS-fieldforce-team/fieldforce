import { Observable } from 'rxjs';
import { PageRequest, PagedResult } from './paged';
import { CustomerDto } from './models';

export interface CustomersQuery extends PageRequest {
  search?: string;
}

export interface CustomerInput {
  name: string;
  contactName: string;
  phone: string;
  email: string;
}

/** /api/customers — docs/api-contract.md §Customers. Admin and Planner. */
export abstract class CustomersApi {
  abstract list(query: CustomersQuery): Observable<PagedResult<CustomerDto>>;
  abstract getById(id: number): Observable<CustomerDto>;
  abstract create(input: CustomerInput): Observable<CustomerDto>;
  abstract update(id: number, input: CustomerInput): Observable<CustomerDto>;
  abstract remove(id: number): Observable<void>;
}
