import { formatDate } from '@angular/common';
import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize, forkJoin, Observable } from 'rxjs';
import { Outbox } from './outbox';
import { FieldApi } from './field-api';
import { isNotOnDuty } from './location-sharing.service';
import { JobDto, JobStatus } from '../../core/api/models';
import { AsyncStateValue, SnackbarService } from '../../shared';

@Injectable()
export class MyDayService {
  private readonly api = inject(FieldApi);
  private readonly toast = inject(SnackbarService);
  private readonly destroy = inject(DestroyRef);
  readonly outbox = inject(Outbox);
  readonly secure = window.isSecureContext;
  readonly date = signal(new Date());
  readonly jobs = signal<JobDto[]>([]);
  readonly state = signal<AsyncStateValue>('loading');
  readonly onDuty = signal(false);
  readonly busy = signal(false);
  readonly current = computed(() => this.jobs().find((j) => j.status === JobStatus.Started));
  readonly next = computed(() => this.jobs().find((j) => j.status === JobStatus.Assigned));

  constructor() {
    this.outbox.sent.pipe(takeUntilDestroyed()).subscribe(() => this.load());
    this.load();
  }

  /** Keep the local calendar date and the API's schedule order. */
  load(): void {
    this.date.set(new Date());
    this.state.set('loading');
    forkJoin({
      jobs: this.api.getMine(formatDate(this.date(), 'yyyy-MM-dd', 'en-US')),
      duty: this.api.me(),
    })
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: ({ jobs, duty }) => {
          this.jobs.set(jobs);
          this.onDuty.set(duty.onDuty);
          this.state.set(jobs.length ? 'ready' : 'empty');
        },
        error: () => this.state.set('error'),
      });
  }

  /** Change duty only when secure browser features are available. */
  toggleDuty(): void {
    if (!this.secure || this.busy()) return;
    const ending = this.onDuty();
    this.save(this.api.duty(ending), ending ? 'You are off duty.' : 'You are on duty.');
  }

  /** Start the first assigned job once the current job is finished. */
  start(job = this.next()): void {
    if (
      !job ||
      job.status !== JobStatus.Assigned ||
      this.current() ||
      !this.onDuty() ||
      this.busy()
    )
      return;
    this.save(
      this.outbox.submit({
        jobId: job.id,
        title: job.title,
        kind: 'start',
        clientRequestId: crypto.randomUUID(),
      }),
      'Job started.',
    );
  }

  /** Only an active job accepts a failure reason. */
  fail(job: JobDto, reason: string): void {
    if (job.status !== JobStatus.Started || this.busy() || reason.trim().length < 5) return;
    this.save(
      this.outbox.submit({
        jobId: job.id,
        title: job.title,
        kind: 'fail',
        clientRequestId: crypto.randomUUID(),
        reason: reason.trim(),
      }),
      'Job marked as failed.',
    );
  }
  private save(request: Observable<unknown>, message: string): void {
    this.busy.set(true);
    request
      .pipe(
        takeUntilDestroyed(this.destroy),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: (sent) => {
          if (sent === false) return;
          this.toast.success(message);
          this.load();
        },
        error: (error: unknown) => {
          if (isNotOnDuty(error)) {
            // The server closed the session (12 h or midnight, specification §9.1).
            this.onDuty.set(false);
            this.toast.error('Your duty has ended. Go on duty again to start the job.');
            this.load();
            return;
          }
          this.toast.error('Could not save the change. Please try again.');
        },
      });
  }
}
