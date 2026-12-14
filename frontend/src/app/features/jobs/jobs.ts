import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty Jobs page: its owner builds it inside this folder. */
@Component({
  selector: 'app-jobs',
  template: '<h1>Jobs</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Jobs {}
