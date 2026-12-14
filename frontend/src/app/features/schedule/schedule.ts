import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty Schedule page: its owner builds it inside this folder. */
@Component({
  selector: 'app-schedule',
  template: '<h1>Schedule</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Schedule {}
