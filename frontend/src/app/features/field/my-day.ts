import { ChangeDetectionStrategy, Component } from '@angular/core';
import { DutyToggle } from './duty-toggle';

/** Empty My day page: its owner builds it inside this folder. */
@Component({
  selector: 'app-my-day',
  imports: [DutyToggle],
  template: '<app-duty-toggle /><h1>My day</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MyDay {}
