import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, OnDestroy, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';
import { DutyService } from './duty.service';

/** At most one location is sent per this many seconds (specification §4 rule 6). */
export const PING_INTERVAL_SECONDS = 30;

const NOT_ON_DUTY_CODE = 'NOT_ON_DUTY';

export const LOCATION_DENIED_MESSAGE =
  'Location is blocked, so nothing is shared. Allow location for this site in your browser settings, then try again.';
export const LOCATION_UNAVAILABLE_MESSAGE =
  'Your location is not available right now. It will be shared again as soon as it is.';
export const LOCATION_UNSUPPORTED_MESSAGE =
  'This device cannot share its location, so nothing is shared.';
export const LOCATION_SEND_FAILED_MESSAGE =
  'Could not send your location. It will be sent again shortly.';

/** The body of POST /locations. */
interface LocationPing {
  latitude: number;
  longitude: number;
  accuracy: number;
  recordedAt: string;
}

/**
 * Watches the device position while on duty and sends it, at most once every
 * PING_INTERVAL_SECONDS (privacy layer 1, specification §9.1). Provided by the component that
 * shows the toggle, not by the root, so leaving the screen destroys it and stops the watch.
 */
@Injectable()
export class LocationSharing implements OnDestroy {
  private readonly http = inject(HttpClient);
  private readonly duty = inject(DutyService);

  /** True while the browser is watching the position. */
  readonly watching = signal(false);
  /** Why the location is not being shared right now, or null. */
  readonly problem = signal<string | null>(null);

  private watchId: number | null = null;
  private lastSentAt: number | null = null;

  /** Start watching. Does nothing when a watch is already running. */
  start(): void {
    if (this.watchId !== null) return;
    this.problem.set(null);
    if (!('geolocation' in navigator)) {
      this.problem.set(LOCATION_UNSUPPORTED_MESSAGE);
      return;
    }
    this.lastSentAt = null;
    this.watchId = navigator.geolocation.watchPosition(
      (position) => this.onPosition(position),
      (error) => this.onError(error),
      { enableHighAccuracy: true },
    );
    this.watching.set(true);
  }

  /** Stop watching and forget the last send. */
  stop(): void {
    if (this.watchId !== null) {
      navigator.geolocation.clearWatch(this.watchId);
      this.watchId = null;
    }
    this.watching.set(false);
    this.problem.set(null);
  }

  ngOnDestroy(): void {
    this.stop();
  }

  private onPosition(position: GeolocationPosition): void {
    if (this.watchId === null) return; // a late callback after stop() must send nothing
    const now = Date.now();
    if (this.lastSentAt !== null && now - this.lastSentAt < PING_INTERVAL_SECONDS * 1000) return;
    this.lastSentAt = now;
    void this.send({
      latitude: position.coords.latitude,
      longitude: position.coords.longitude,
      accuracy: position.coords.accuracy,
      recordedAt: new Date(position.timestamp).toISOString(),
    });
  }

  private onError(error: GeolocationPositionError): void {
    if (error.code === error.PERMISSION_DENIED) {
      // The browser will not call again, so end the watch and show why.
      this.stop();
      this.problem.set(LOCATION_DENIED_MESSAGE);
      return;
    }
    // Position unavailable or timed out: the watch keeps running and recovers by itself.
    this.problem.set(LOCATION_UNAVAILABLE_MESSAGE);
  }

  private async send(ping: LocationPing): Promise<void> {
    try {
      await firstValueFrom(this.http.post(`${environment.apiBaseUrl}/locations`, ping));
    } catch (error) {
      if (this.watchId === null) return; // stopped while the request was in flight
      if (isNotOnDuty(error)) {
        this.duty.markOffDuty();
      } else {
        this.problem.set(LOCATION_SEND_FAILED_MESSAGE);
      }
      return;
    }
    if (this.watchId !== null) this.problem.set(null);
  }
}

/** The API refuses a location when no duty session is open (403 NOT_ON_DUTY). */
function isNotOnDuty(error: unknown): boolean {
  return (
    error instanceof HttpErrorResponse &&
    error.status === 403 &&
    (error.error as { code?: string } | null)?.code === NOT_ON_DUTY_CODE
  );
}
