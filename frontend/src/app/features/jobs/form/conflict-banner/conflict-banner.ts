import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { relativeTime } from '../job-form.helpers';

export interface ConflictInfo {
  /** Who made the change (display name), e.g. "Sara (planner)". */
  actor: string | null;
  /** What they did, e.g. "assigned it to Hira Khan". */
  action: string | null;
  /** When they did it (ISO timestamp). */
  at: string | null;
}

/**
 * The yellow "someone else changed this" banner — docs/diagrams/wireframes/08-job-form-conflict.png.
 * Pure presentation: the form owns the state, this component only renders it
 * and emits the two user actions.
 */
@Component({
  selector: 'app-conflict-banner',
  templateUrl: './conflict-banner.html',
  styleUrl: './conflict-banner.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConflictBanner {
  readonly info = input.required<ConflictInfo>();
  readonly keepEditing = output<void>();
  readonly reload = output<void>();

  protected readonly when = computed(() => {
    const at = this.info().at;
    return at ? relativeTime(at) : null;
  });
}
