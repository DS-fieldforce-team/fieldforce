import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { Priority } from '../../core/api/models';

interface BadgeDisplay {
  label: string;
  modifier: 'high' | 'urgent';
  aria: string;
}

const DISPLAY: Partial<Record<Priority, BadgeDisplay>> = {
  High: { label: 'HIGH', modifier: 'high', aria: 'High priority' },
};

/**
 * Priority chip beside a job's title — ui-design-system §5.6.
 * Shows nothing for Low/Medium; HIGH in amber. When the caller sets
 * `overdue=true`, a high-priority job becomes URGENT (red).
 */
@Component({
  selector: 'app-priority-badge',
  template: `
    @if (display(); as d) {
      <span class="badge" [class]="'badge--' + d.modifier" role="status" [attr.aria-label]="d.aria">
        {{ d.label }}
      </span>
    }
  `,
  styleUrl: './priority-badge.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PriorityBadge {
  readonly priority = input.required<Priority>();
  readonly overdue = input(false);

  protected readonly display = computed<BadgeDisplay | null>(() => {
    if (this.priority() === 'High' && this.overdue()) {
      return { label: 'URGENT', modifier: 'urgent', aria: 'Urgent: overdue high-priority job' };
    }
    return DISPLAY[this.priority()] ?? null;
  });
}
