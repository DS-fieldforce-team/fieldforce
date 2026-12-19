import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  untracked,
} from '@angular/core';
import { outputFromObservable } from '@angular/core/rxjs-interop';
import { LocationSharing } from './location-sharing.service';

/**
 * The "ON DUTY — location shared" banner (specification §9.1). While `onDuty` is true it watches
 * the position and sends it; while false, or once destroyed, it watches nothing.
 */
@Component({
  selector: 'app-location-banner',
  providers: [LocationSharing],
  templateUrl: './location-banner.html',
  styleUrl: './location-banner.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LocationBanner {
  protected readonly sharing = inject(LocationSharing);

  readonly onDuty = input.required<boolean>();
  /** The API refused a location because no duty session is open: the screen must show off duty. */
  readonly notOnDuty = outputFromObservable(this.sharing.notOnDuty);

  /** The position is really being sent. */
  protected readonly shared = computed(
    () => this.sharing.watching() && this.sharing.problem() === null,
  );
  /** The watch ended (permission blocked, or no support), so the person can ask for it again. */
  protected readonly canRetry = computed(
    () => !this.sharing.watching() && this.sharing.problem() !== null,
  );

  constructor() {
    effect(() => {
      const onDuty = this.onDuty();
      untracked(() => (onDuty ? this.sharing.start() : this.sharing.stop()));
    });
  }
}
