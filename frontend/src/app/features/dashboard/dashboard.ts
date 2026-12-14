import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty Dashboard page: its owner builds it inside this folder. */
@Component({
  selector: 'app-dashboard',
  template: '<h1>Dashboard</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Dashboard {}
