import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { UserDto } from './models';
import { PagedResult } from './paged';
import { toQueryParams } from './query-params';
import { UserCreate, UserUpdate, UsersApi, UsersQuery } from './users.api';

/** The real /api/users calls (docs/api-contract.md §Users). Admin only. */
@Injectable()
export class HttpUsersApi extends UsersApi {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiBaseUrl}/users`;

  list(query: UsersQuery): Observable<PagedResult<UserDto>> {
    return this.http.get<PagedResult<UserDto>>(this.url, { params: toQueryParams(query) });
  }

  getById(id: number): Observable<UserDto> {
    return this.http.get<UserDto>(`${this.url}/${id}`);
  }

  create(input: UserCreate): Observable<UserDto> {
    return this.http.post<UserDto>(this.url, input);
  }

  update(id: number, input: UserUpdate): Observable<UserDto> {
    return this.http.put<UserDto>(`${this.url}/${id}`, input);
  }

  resetPassword(id: number, newPassword: string): Observable<void> {
    return this.http.post<void>(`${this.url}/${id}/reset-password`, { newPassword });
  }
}
