import { ChangeDetectionStrategy, Component, inject, input, output, signal } from '@angular/core';
import { JobReport } from './job-report';
import { JobDto, JobStatus } from '../../core/api/models';
import { StatusChip, ConfirmDialogService } from '../../shared';
import { MyDayService } from './my-day.service';

@Component({
  selector: 'app-job-detail',
  imports: [StatusChip, JobReport],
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
  protected readonly reporting = signal(false);
  protected readonly failing = signal(false);
  protected readonly choices = [
    'Customer not on site',
    'Site locked / no access',
    'Parts or tools missing',
    'Unsafe to work',
    'Other',
  ];
  protected readonly category = signal('');
  protected readonly reason = signal('');
  private readonly dialog = inject(ConfirmDialogService);

  protected async confirmFailure(): Promise<void> {
    const job = this.job();
    const details = this.reason().trim();
    const reason = this.category() + ': ' + details;
    if (
      !this.category() ||
      details.length < 5 ||
      reason.length > 500 ||
      this.day.outbox.has(job.id) ||
      job.status !== JobStatus.Started
    )
      return;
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
