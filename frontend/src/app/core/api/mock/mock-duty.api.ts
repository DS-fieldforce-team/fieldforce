import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { DutyStatusDto } from '../models';
import { DutyApi } from '../duty.api';
import { MockStore } from './mock-store';

@Injectable()
export class MockDutyApi extends DutyApi {
  private readonly store = inject(MockStore);
  /** No caller context in mocks — stand in for the seeded field user Usman. */
  private readonly callerId = 3;

  start(): Observable<void> {
    const existing = this.store.duty.get(this.callerId);
    if (!existing?.onDuty) {
      this.store.duty.set(this.callerId, { onDuty: true, startedAt: new Date().toISOString() });
    }
    return of(void 0);
  }

  end(): Observable<void> {
    this.store.duty.set(this.callerId, { onDuty: false, startedAt: null });
    return of(void 0);
  }

  me(): Observable<DutyStatusDto> {
    const current = this.store.duty.get(this.callerId) ?? { onDuty: false, startedAt: null };
    return of({ ...current });
  }
}
