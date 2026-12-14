import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty My day page: its owner builds it inside this folder. */
@Component({
  selector: 'app-my-day',
  template: '<h1>My day</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MyDay {}
