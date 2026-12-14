import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty Customers and sites page: its owner builds it inside this folder. */
@Component({
  selector: 'app-customers',
  template: '<h1>Customers and sites</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Customers {}
