import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { UserDto } from '../models';
import { PagedResult, applyPaging } from '../paged';
import { UserCreate, UserUpdate, UsersApi, UsersQuery } from '../users.api';
import { problem } from './mock-errors';
import { MockStore } from './mock-store';

@Injectable()
export class MockUsersApi extends UsersApi {
  private readonly store = inject(MockStore);

  list(query: UsersQuery): Observable<PagedResult<UserDto>> {
    const term = query.search?.trim().toLowerCase();
    const filtered = this.store.users
      .filter((u) => (query.role ? u.role === query.role : true))
      .filter((u) => (query.isActive === undefined ? true : u.isActive === query.isActive))
      .filter((u) =>
        term
          ? u.fullName.toLowerCase().includes(term) || u.email.toLowerCase().includes(term)
          : true,
      )
      .slice()
      .sort((a, b) => a.fullName.localeCompare(b.fullName) || a.id - b.id);
    return of(applyPaging(filtered, query));
  }

  getById(id: number): Observable<UserDto> {
    const user = this.store.users.find((u) => u.id === id);
    if (!user) return problem(404, 'NOT_FOUND', `User ${id} not found`);
    return of({ ...user });
  }

  create(input: UserCreate): Observable<UserDto> {
    if (this.store.users.some((u) => u.email.toLowerCase() === input.email.toLowerCase())) {
      return problem(400, 'VALIDATION_FAILED', 'Check the fields.', {
        errors: { email: ['This email is already in use.'] },
      });
    }
    const created: UserDto = {
      id: this.store.newUserId(),
      fullName: input.fullName,
      email: input.email,
      role: input.role,
      isActive: true,
    };
    this.store.users.push(created);
    return of({ ...created });
  }

  update(id: number, input: UserUpdate): Observable<UserDto> {
    const user = this.store.users.find((u) => u.id === id);
    if (!user) return problem(404, 'NOT_FOUND', `User ${id} not found`);
    Object.assign(user, input);
    return of({ ...user });
  }

  resetPassword(id: number, newPassword: string): Observable<void> {
    // Mocks never store a password hash; the real backend hashes and bumps token_version.
    void newPassword;
    const user = this.store.users.find((u) => u.id === id);
    if (!user) return problem(404, 'NOT_FOUND', `User ${id} not found`);
    return of(void 0);
  }
}
