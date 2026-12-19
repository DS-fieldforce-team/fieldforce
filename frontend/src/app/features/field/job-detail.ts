import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';
import { JobDto, JobStatus } from '../../core/api/models';
import { StatusChip, ConfirmDialogService } from '../../shared';
import { MyDayService } from './my-day.service';

@Component({
  selector: 'app-job-detail',
  imports: [StatusChip],
  templateUrl: './job-detail.html',
  styleUrl: './job-detail.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class JobDetail {
  readonly job = input.required<JobDto>();
  readonly offline = input.required<boolean>();
  readonly back = output<void>();
  protected readonly day = inject(MyDayService);
  protected readonly status = JobStatus;
  protected readonly reason = signal('');
  private readonly dialog = inject(ConfirmDialogService);

  protected async confirmFailure(): Promise<void> {
    const job = this.job();
    const reason = this.reason().trim();
    if (reason.length < 5 || this.offline() || job.status !== JobStatus.Started) return;
    if (
      await this.dialog.ask({
        title: 'Mark job as failed?',
        message: reason,
        confirmLabel: 'Mark as failed',
        danger: true,
      })
    ) {
      this.day.fail(job, reason);
    }
  }
}
