import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  untracked,
} from '@angular/core';
import { MatButton } from '@angular/material/button';
import { MatProgressSpinner } from '@angular/material/progress-spinner';
import { DutyService } from './duty.service';
import { LocationSharing } from './location-sharing.service';

/**
 * The duty bar at the top of My day (F1): shows whether location is being shared and lets the
 * field member go on or off duty. The position is watched only while this component is alive
 * and the member is on duty.
 */
@Component({
  selector: 'app-duty-toggle',
  imports: [MatButton, MatProgressSpinner],
  providers: [LocationSharing],
  templateUrl: './duty-toggle.html',
  styleUrl: './duty-toggle.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DutyToggle {
  protected readonly duty = inject(DutyService);
  protected readonly sharing = inject(LocationSharing);

  /** On duty and the position is really being sent. */
  protected readonly shared = computed(
    () => this.duty.onDuty() && this.sharing.watching() && this.sharing.problem() === null,
  );

  /** A failed duty request, else the reason the location is not being shared. */
  protected readonly message = computed(
    () => this.duty.error() ?? (this.duty.onDuty() ? this.sharing.problem() : null),
  );
  /** The watch ended (permission blocked, or no support), so the person can ask for it again. */
  protected readonly canRetrySharing = computed(
    () => this.duty.onDuty() && !this.sharing.watching() && this.sharing.problem() !== null,
  );

  constructor() {
    void this.duty.load();
    effect(() => {
      const onDuty = this.duty.onDuty();
      untracked(() => (onDuty ? this.sharing.start() : this.sharing.stop()));
    });
  }

  protected toggle(): void {
    void (this.duty.onDuty() ? this.duty.end() : this.duty.start());
  }
}
