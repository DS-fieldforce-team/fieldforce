import { Observable } from 'rxjs';
import { PageRequest, PagedResult } from './paged';
import { Role, UserDto } from './models';

export interface UsersQuery extends PageRequest {
  role?: Role;
  isActive?: boolean;
  search?: string;
}

export interface UserCreate {
  fullName: string;
  email: string;
  password: string;
  role: Role;
}

export interface UserUpdate {
  fullName: string;
  email: string;
  role: Role;
  isActive: boolean;
}

/** /api/users — docs/api-contract.md §Users. Admin-only. */
export abstract class UsersApi {
  abstract list(query: UsersQuery): Observable<PagedResult<UserDto>>;
  abstract getById(id: number): Observable<UserDto>;
  abstract create(input: UserCreate): Observable<UserDto>;
  abstract update(id: number, input: UserUpdate): Observable<UserDto>;
  abstract resetPassword(id: number, newPassword: string): Observable<void>;
}
