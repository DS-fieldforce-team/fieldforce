import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty Live map page: its owner builds it inside this folder. */
@Component({
  selector: 'app-live-map',
  template: '<h1>Live map</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LiveMap {}
