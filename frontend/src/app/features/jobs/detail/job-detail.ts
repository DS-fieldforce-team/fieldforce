import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { JobsApi } from '../../../core/api/jobs.api';
import { JobDto, JobHistoryEntry, JobStatus, ReportDto, UserRef } from '../../../core/api/models';
import { ReportsApi } from '../../../core/api/reports.api';
import { UsersApi } from '../../../core/api/users.api';
import { AsyncState, AsyncStateValue } from '../../../shared/async-state/async-state';
import { ConfirmDialogService } from '../../../shared/confirm-dialog/confirm-dialog';
import { PriorityBadge } from '../../../shared/priority-badge/priority-badge';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';
import { StatusChip } from '../../../shared/status-chip/status-chip';
import { AssignDialogService } from './assign-dialog/assign-dialog';
import { formatLongDate, hhmmOnly, lockedMessage, tookFromHistory } from './job-detail.helpers';
import { PhotoViewer, PhotoViewerData } from './photo-viewer/photo-viewer';
import { StatusTimeline } from './status-timeline/status-timeline';

/**
 * Job detail (S7) — docs/diagrams/wireframes/09-job-detail.png. Office roles
 * only; read-only unless the status is Created or Assigned, in which case the
 * action row surfaces Edit / Delete / Assign (per docs/api-contract.md §Jobs).
 */
@Component({
  selector: 'app-job-detail',
  imports: [AsyncState, PriorityBadge, RouterLink, StatusChip, StatusTimeline],
  templateUrl: './job-detail.html',
  styleUrl: './job-detail.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class JobDetail {
  private readonly jobsApi = inject(JobsApi);
  private readonly reportsApi = inject(ReportsApi);
  private readonly usersApi = inject(UsersApi);
  private readonly router = inject(Router);
  private readonly dialog = inject(MatDialog);
  private readonly confirmSvc = inject(ConfirmDialogService);
  private readonly assignSvc = inject(AssignDialogService);
  private readonly snackbar = inject(SnackbarService);

  readonly jobId = input.required<number, string>({ transform: (v) => Number(v) });

  protected readonly job = signal<JobDto | null>(null);
  protected readonly history = signal<JobHistoryEntry[]>([]);
  protected readonly report = signal<ReportDto | null>(null);
  protected readonly staff = signal<UserRef[]>([]);
  protected readonly state = signal<AsyncStateValue>('loading');
  protected readonly working = signal(false);

  protected readonly took = computed(() => tookFromHistory(this.history()));
  protected readonly locked = computed(() => {
    const j = this.job();
    return j ? lockedMessage(j.status) : null;
  });
  protected readonly canEdit = computed(() => {
    const s = this.job()?.status;
    return s === JobStatus.Created || s === JobStatus.Assigned;
  });
  protected readonly canDelete = computed(() => this.job()?.status === JobStatus.Created);
  protected readonly canAssign = computed(() => this.job()?.status === JobStatus.Created);
  protected readonly canReassign = computed(() => this.job()?.status === JobStatus.Assigned);

  protected readonly JobStatus = JobStatus;

  constructor() {
    effect(() => {
      const id = this.jobId();
      untracked(() => void this.load(id));
    });
  }

  protected formatDate(iso: string): string {
    return formatLongDate(iso);
  }

  protected formatWindow(job: JobDto): string {
    return `${hhmmOnly(job.windowStart)}–${hhmmOnly(job.windowEnd)}`;
  }

  protected retry(): void {
    void this.load(this.jobId());
  }

  protected async openPhoto(startIndex: number): Promise<void> {
    const r = this.report();
    if (!r) return;
    const data: PhotoViewerData = { photos: r.photos, startIndex };
    this.dialog.open(PhotoViewer, { data, panelClass: 'photo-viewer-panel', maxWidth: '100vw' });
  }

  protected async onDelete(): Promise<void> {
    const job = this.job();
    if (!job) return;
    const ok = await this.confirmSvc.ask({
      title: `Delete "${job.title}"?`,
      message: 'This cannot be undone. Only jobs that have not been assigned can be deleted.',
      confirmLabel: 'Delete',
      danger: true,
    });
    if (!ok) return;
    this.working.set(true);
    try {
      await firstValueFrom(this.jobsApi.remove(job.id));
      this.snackbar.success('Job deleted.');
      void this.router.navigate(['/jobs']);
    } catch (error) {
      this.showError(error, 'Could not delete the job.');
    } finally {
      this.working.set(false);
    }
  }

  protected async onUnassign(): Promise<void> {
    const job = this.job();
    if (!job) return;
    const ok = await this.confirmSvc.ask({
      title: `Unassign ${job.assignedTo?.fullName ?? 'this job'}?`,
      message: 'The job will be back in the Unassigned list for planners to pick up.',
      confirmLabel: 'Unassign',
    });
    if (!ok) return;
    this.working.set(true);
    try {
      await firstValueFrom(this.jobsApi.unassign(job.id, { version: job.version }));
      this.snackbar.success('Job unassigned.');
      await this.load(job.id);
    } catch (error) {
      this.showError(error, 'Could not unassign the job.');
    } finally {
      this.working.set(false);
    }
  }

  protected async onAssign(mode: 'assign' | 'reassign'): Promise<void> {
    const job = this.job();
    if (!job) return;
    await this.ensureStaff();
    const staffId = await this.assignSvc.pick({
      title: mode === 'reassign' ? 'Reassign this job' : 'Assign this job',
      staff: this.staff(),
      currentAssigneeId: job.assignedTo?.id ?? null,
      confirmLabel: mode === 'reassign' ? 'Reassign' : 'Assign',
    });
    if (staffId === null) return;
    this.working.set(true);
    try {
      await firstValueFrom(this.jobsApi.assign(job.id, { staffId, version: job.version }));
      this.snackbar.success(mode === 'reassign' ? 'Job reassigned.' : 'Job assigned.');
      await this.load(job.id);
    } catch (error) {
      this.showError(error, 'Could not assign the job.');
    } finally {
      this.working.set(false);
    }
  }

  private async load(id: number): Promise<void> {
    if (!Number.isFinite(id)) return;
    this.state.set('loading');
    try {
      const [job, history] = await Promise.all([
        firstValueFrom(this.jobsApi.getById(id)),
        firstValueFrom(this.jobsApi.getHistory(id)),
      ]);
      this.job.set(job);
      this.history.set(history);
      if (job.status === JobStatus.Completed) {
        try {
          const report = await firstValueFrom(this.reportsApi.getForJob(id));
          this.report.set(report);
        } catch {
          this.report.set(null);
        }
      } else {
        this.report.set(null);
      }
      this.state.set('ready');
    } catch {
      this.state.set('error');
    }
  }

  private async ensureStaff(): Promise<void> {
    if (this.staff().length > 0) return;
    try {
      const page = await firstValueFrom(this.usersApi.list({ pageSize: 100 }));
      this.staff.set(page.items.filter((u) => u.isActive && u.role === 'FieldStaff'));
    } catch {
      this.staff.set([]);
    }
  }

  private showError(error: unknown, fallback: string): void {
    const problem = error instanceof HttpErrorResponse ? error.error : null;
    const detail = typeof problem?.detail === 'string' ? problem.detail : null;
    this.snackbar.error(detail ?? fallback);
  }
}
