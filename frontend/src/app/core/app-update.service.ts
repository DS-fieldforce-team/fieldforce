import { Injectable, inject } from '@angular/core';
import { SwUpdate } from '@angular/service-worker';
import { NavigationEnd, Router } from '@angular/router';
import { filter } from 'rxjs';

const CHECK_EVERY_MS = 10 * 60 * 1000;

/**
 * Picks up a new deploy without anyone clearing their cache. The service worker downloads the new
 * version in the background; we switch to it the next time the person moves to another screen, so
 * a form that is being filled in is never thrown away by a surprise reload.
 */
@Injectable({ providedIn: 'root' })
export class AppUpdateService {
  private readonly updates = inject(SwUpdate);
  private readonly router = inject(Router);
  private newVersionReady = false;

  start(): void {
    if (!this.updates.isEnabled) return;
    this.updates.versionUpdates
      .pipe(filter((event) => event.type === 'VERSION_READY'))
      .subscribe(() => (this.newVersionReady = true));
    // The service worker's cache is broken beyond repair (for example a half-deleted deploy).
    // A plain reload fetches a clean copy.
    this.updates.unrecoverable.subscribe(() => this.reload());
    this.router.events.pipe(filter((event) => event instanceof NavigationEnd)).subscribe(() => {
      if (this.newVersionReady) void this.updates.activateUpdate().then(() => this.reload());
    });
    setInterval(() => void this.updates.checkForUpdate().catch(() => undefined), CHECK_EVERY_MS);
  }

  protected reload(): void {
    window.location.reload();
  }
}
