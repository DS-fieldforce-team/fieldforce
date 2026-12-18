import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';

/** The answer of GET /duty/me, POST /duty/start and POST /duty/end. */
export interface DutyStatus {
  onDuty: boolean;
  startedAt: string | null;
}

/** What to tell the person when a duty request fails. */
export function dutyErrorMessage(error: unknown, whenTrying: string): string {
  if (error instanceof HttpErrorResponse && error.status === 0) {
    return `Cannot reach the server. Check your connection and ${whenTrying}.`;
  }
  return `Something went wrong. Try again to ${whenTrying}.`;
}

/** Whether the signed-in field member is on duty (privacy layer 1: no sharing while off duty). */
@Injectable({ providedIn: 'root' })
export class DutyService {
  private readonly http = inject(HttpClient);

  readonly onDuty = signal(false);
  readonly startedAt = signal<string | null>(null);
  /** False until the first answer from GET /duty/me arrives. */
  readonly loaded = signal(false);
  /** True while any duty request is in flight; the toggle is disabled meanwhile. */
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);

  /** Ask the API whether a duty session is open. */
  load(): Promise<void> {
    return this.run(
      () => this.http.get<DutyStatus>(`${environment.apiBaseUrl}/duty/me`),
      'check your duty status',
    );
  }

  /** Open a duty session (the API treats a repeat as a no-op). */
  start(): Promise<void> {
    return this.run(
      () => this.http.post<DutyStatus>(`${environment.apiBaseUrl}/duty/start`, {}),
      'go on duty',
    );
  }

  /** Close the duty session. */
  end(): Promise<void> {
    return this.run(
      () => this.http.post<DutyStatus>(`${environment.apiBaseUrl}/duty/end`, {}),
      'go off duty',
    );
  }

  /** The API said no session is open (403 NOT_ON_DUTY), so the screen must say so too. */
  markOffDuty(): void {
    this.onDuty.set(false);
    this.startedAt.set(null);
  }

  private async run(request: () => Observable<DutyStatus>, whenTrying: string): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      const status = await firstValueFrom(request());
      this.onDuty.set(status.onDuty);
      this.startedAt.set(status.startedAt);
      this.loaded.set(true);
    } catch (error) {
      this.error.set(dutyErrorMessage(error, whenTrying));
    } finally {
      this.busy.set(false);
    }
  }
}
