import { ChangeDetectionStrategy, Component } from '@angular/core';

/** Empty Users page: its owner builds it inside this folder. */
@Component({
  selector: 'app-users',
  template: '<h1>Users</h1>',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Users {}
