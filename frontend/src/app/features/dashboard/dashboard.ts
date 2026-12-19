import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { RouterLink } from '@angular/router';
import {
  AttentionJob,
  DashboardService,
  DashboardSummary,
  todayInKarachi,
} from './dashboard.service';

interface Counter {
  key: keyof DashboardSummary;
  label: string;
  caption: string;
  tone: 'success' | 'warning' | 'danger' | 'neutral';
  /** Query parameters the job list is opened with. */
  filter: Record<string, string>;
}

/** Dashboard (S2): the four counters and the jobs that need attention today. */
@Component({
  selector: 'app-dashboard',
  imports: [DatePipe, MatButtonModule, RouterLink],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Dashboard {
  private readonly dashboard = inject(DashboardService);

  protected readonly today = todayInKarachi();
  protected readonly state = this.dashboard.state;
  protected readonly summary = this.dashboard.summary;
  protected readonly attention = this.dashboard.attention;

  /** Each counter opens the job list filtered the same way the server counts it. */
  protected readonly counters: Counter[] = [
    {
      key: 'completedToday',
      label: 'Completed today',
      caption: 'jobs finished today',
      tone: 'success',
      filter: { status: 'Completed', from: this.today, to: this.today },
    },
    {
      key: 'inProgress',
      label: 'In progress',
      caption: 'started, not finished',
      tone: 'warning',
      filter: { status: 'Started' },
    },
    {
      key: 'overdue',
      label: 'Overdue',
      caption: 'window passed, not done',
      tone: 'danger',
      filter: { overdue: 'true', to: this.today },
    },
    {
      key: 'unassigned',
      label: 'Not yet assigned',
      caption: 'today and later',
      tone: 'neutral',
      filter: { unassigned: 'true', from: this.today },
    },
  ];

  protected readonly hiddenCount = computed(() => {
    const list = this.attention();
    return list === null ? 0 : list.totalCount - list.items.length;
  });

  constructor() {
    void this.reload();
  }

  protected reload(): Promise<void> {
    return this.dashboard.load(this.today);
  }

  /** "Started · overdue", "Created": the status word, plus why the job is listed when overdue. */
  protected statusText(job: AttentionJob): string {
    return job.reason === 'overdue' ? `${job.status} · overdue` : job.status;
  }
}
