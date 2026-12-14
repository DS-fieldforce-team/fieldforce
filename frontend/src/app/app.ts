import { ChangeDetectionStrategy, Component } from '@angular/core';
import { MatToolbarModule } from '@angular/material/toolbar';
import { RouterOutlet } from '@angular/router';

/** App shell: toolbar above the routed page. */
@Component({
  selector: 'app-root',
  imports: [MatToolbarModule, RouterOutlet],
  template: `
    <mat-toolbar>FieldForce</mat-toolbar>
    <router-outlet />
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {}
