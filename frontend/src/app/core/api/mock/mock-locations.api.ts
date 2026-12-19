import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { CurrentLocationDto, LocationPing } from '../models';
import { LocationsApi } from '../locations.api';
import { problem } from './mock-errors';
import { MockStore } from './mock-store';

@Injectable()
export class MockLocationsApi extends LocationsApi {
  private readonly store = inject(MockStore);
  /** No caller context in mocks — stand in for the seeded field user Usman. */
  private readonly callerId = 3;

  post(ping: LocationPing): Observable<void> {
    if (!this.store.duty.get(this.callerId)?.onDuty) {
      return problem(403, 'NOT_ON_DUTY', 'Caller is not on duty.');
    }
    const caller = this.store.users.find((u) => u.id === this.callerId);
    if (!caller) return problem(404, 'NOT_FOUND', 'Caller missing from mock seed.');
    const existing = this.store.locations.findIndex((l) => l.user.id === this.callerId);
    const activeJob = this.store.jobs.find(
      (j) => j.assignedTo?.id === this.callerId && j.status === 'Started',
    );
    const row: CurrentLocationDto = {
      user: { id: caller.id, fullName: caller.fullName },
      latitude: ping.latitude,
      longitude: ping.longitude,
      recordedAt: ping.recordedAt,
      currentJob: activeJob ? { id: activeJob.id, title: activeJob.title } : null,
    };
    if (existing === -1) this.store.locations.push(row);
    else this.store.locations[existing] = row;
    return of(void 0);
  }

  current(): Observable<CurrentLocationDto[]> {
    return of(
      this.store.locations.map((l) => ({
        ...l,
        user: { ...l.user },
        currentJob: l.currentJob ? { ...l.currentJob } : null,
      })),
    );
  }
}
