import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { JobHistoryEntry } from '../../../../core/api/models';
import { relativeTime } from '../../form/job-form.helpers';
import { newestFirst } from '../job-detail.helpers';

interface TimelineItem extends JobHistoryEntry {
  when: string;
}

/**
 * Right-column history timeline — docs/diagrams/wireframes/09-job-detail.png.
 * Pure input→render: parent owns the entries, this component only lays them
 * out newest-first with the status dot, actor and relative time.
 */
@Component({
  selector: 'app-status-timeline',
  templateUrl: './status-timeline.html',
  styleUrl: './status-timeline.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatusTimeline {
  readonly entries = input.required<JobHistoryEntry[]>();

  protected readonly items = computed<TimelineItem[]>(() =>
    newestFirst(this.entries()).map((entry) => ({
      ...entry,
      when: relativeTime(entry.changedAt),
    })),
  );
}
