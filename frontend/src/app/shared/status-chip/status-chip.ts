import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { JobStatus } from '../../core/api/models';

export type StatusChipSize = 'sm' | 'md';

interface StatusDisplay {
  label: string;
  iconPath: string;
  modifier: string;
}

// Icon paths from Material Symbols equivalents (ui-design-system §2.2). Inlined
// as SVG so the chip renders without an icon font — status must never be colour
// alone, so the icon is a hard requirement.
const DISPLAY: Record<JobStatus, StatusDisplay> = {
  [JobStatus.Created]: {
    label: 'Created',
    modifier: 'created',
    iconPath: 'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm0 2a8 8 0 1 1 0 16 8 8 0 0 1 0-16Z',
  },
  [JobStatus.Assigned]: {
    label: 'Assigned',
    modifier: 'assigned',
    iconPath: 'M12 12a4 4 0 1 0-4-4 4 4 0 0 0 4 4Zm0 2c-3.3 0-8 1.7-8 5v3h16v-3c0-3.3-4.7-5-8-5Z',
  },
  [JobStatus.Started]: {
    label: 'Started',
    modifier: 'started',
    iconPath: 'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm-2 14.5v-9l7 4.5Z',
  },
  [JobStatus.Completed]: {
    label: 'Completed',
    modifier: 'completed',
    iconPath:
      'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm-1.3 14.3L6.5 12l1.4-1.4 2.8 2.8 5.4-5.4 1.4 1.4Z',
  },
  [JobStatus.Failed]: {
    label: 'Failed',
    modifier: 'failed',
    iconPath:
      'M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm3.5 13.1L14.1 16.5 12 14.4l-2.1 2.1-1.4-1.4L10.6 13 8.5 10.9l1.4-1.4L12 11.6l2.1-2.1 1.4 1.4L13.4 13Z',
  },
};

/**
 * The one approved way to show a job status — see docs/specification.md §7.3
 * and docs/ui-design-system.md §5.2. Icon + word + colour; colour alone is not
 * accessible.
 */
@Component({
  selector: 'app-status-chip',
  templateUrl: './status-chip.html',
  styleUrl: './status-chip.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatusChip {
  readonly status = input.required<JobStatus>();
  readonly size = input<StatusChipSize>('md');
  protected readonly display = computed(() => DISPLAY[this.status()]);
}
