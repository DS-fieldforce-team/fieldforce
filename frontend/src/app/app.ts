import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MatToolbarModule } from '@angular/material/toolbar';
import { RouterOutlet } from '@angular/router';
import { AuthService } from './core/auth.service';

/** App shell: toolbar above the routed page once someone is signed in (the login page has its own look). */
@Component({
  selector: 'app-root',
  imports: [MatToolbarModule, RouterOutlet],
  template: `
    @if (auth.user()) {
      <mat-toolbar>FieldForce</mat-toolbar>
    }
    <router-outlet />
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {
  protected readonly auth = inject(AuthService);
}
