import { ChangeDetectionStrategy, Component, HostListener, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { AppUpdateService } from './core/app-update.service';

/**
 * Root component. The visible chrome lives in the Shell component, which the
 * router renders for every signed-in route; the login page has its own look.
 */
@Component({
  selector: 'app-root',
  imports: [RouterOutlet],
  template: `
    @if (offlineStart) {
      <main role="status">
        <img src="brand/logo.svg" alt="FieldForce" width="160" />
        <h1>You're offline</h1>
        <p>
          Reconnect to check your session and open your work. Saved uploads stay on this device.
        </p>
        <button type="button" (click)="reconnect()">Try again</button>
      </main>
    } @else {
      <router-outlet />
    }
  `,
  styles: [
    `
      main {
        max-width: 30rem;
        margin: var(--ff-space-12) auto;
        padding: var(--ff-space-6);
        color: var(--ff-text);
        font-size: var(--ff-font-body);
      }
      h1 {
        font-size: var(--ff-font-h1);
      }
      button {
        width: 100%;
        min-height: var(--ff-space-12);
        background: var(--ff-primary);
        border: none;
        border-radius: var(--ff-radius);
        font: inherit;
        color: var(--ff-surface);
      }
    `,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {
  constructor() {
    inject(AppUpdateService).start();
  }

  // A live screen must keep its form when connectivity changes.
  protected readonly offlineStart = !navigator.onLine;
  @HostListener('window:online')
  protected reconnect(): void {
    if (this.offlineStart) window.location.reload();
  }
}
