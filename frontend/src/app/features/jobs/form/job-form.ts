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
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { JobsApi, JobsQuery } from '../../../core/api/jobs.api';
import { JobDto, JobStatus, Priority, SiteDto, UserDto } from '../../../core/api/models';
import { ProblemDetails } from '../../../core/api/mock/mock-errors';
import { SitesApi } from '../../../core/api/sites.api';
import { UsersApi } from '../../../core/api/users.api';
import { applyServerErrors } from '../../../shared/forms/apply-server-errors';
import { SnackbarService } from '../../../shared/snackbar/snackbar.service';
import { StatusChip } from '../../../shared/status-chip/status-chip';
import { ConflictBanner, ConflictInfo } from './conflict-banner/conflict-banner';
import { dtoToFormValue, formValueToCreate, windowValidator } from './job-form.helpers';

type SiteOption = SiteDto & { customerName: string };

/**
 * Job create / edit page (S6) — docs/diagrams/wireframes/08-job-form-conflict.png.
 * Creating a job with an `assignedTo` acts as the assign step
 * (api-contract §Jobs).
 */
@Component({
  selector: 'app-job-form',
  imports: [ConflictBanner, ReactiveFormsModule, RouterLink, StatusChip],
  templateUrl: './job-form.html',
  styleUrl: './job-form.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class JobForm {
  readonly jobId = input<number | null, string | undefined>(null, {
    transform: (v) => (v === undefined ? null : Number(v)),
  });

  private readonly jobs = inject(JobsApi);
  private readonly sitesApi = inject(SitesApi);
  private readonly usersApi = inject(UsersApi);
  private readonly router = inject(Router);
  private readonly snack = inject(SnackbarService);

  protected readonly job = signal<JobDto | null>(null);
  protected readonly sites = signal<SiteOption[]>([]);
  protected readonly staff = signal<UserDto[]>([]);
  protected readonly dayCounts = signal<Record<number, number>>({});
  protected readonly submitting = signal(false);
  protected readonly bannerErrors = signal<string[]>([]);
  protected readonly conflict = signal<ConflictInfo | null>(null);

  protected readonly editing = computed(() => this.jobId() !== null);
  protected readonly priorities = Object.values(Priority) as Priority[];

  protected readonly form = inject(FormBuilder).nonNullable.group(
    {
      title: ['', [Validators.required, Validators.maxLength(200)]],
      description: ['', [Validators.maxLength(4000)]],
      siteId: [null as number | null, [Validators.required]],
      priority: [Priority.Medium as Priority, [Validators.required]],
      jobDate: ['', [Validators.required]],
      windowStart: ['', [Validators.required]],
      windowEnd: ['', [Validators.required]],
      assignedTo: [null as number | null],
    },
    { validators: windowValidator },
  );

  constructor() {
    void this.loadReferenceData();

    // Load the job once `jobId` arrives (in edit mode). Effects fire after
    // inputs are bound, so `this.jobId()` is always defined here.
    effect(() => {
      const id = this.jobId();
      untracked(() => {
        if (id === null) return;
        void this.loadJob(id);
      });
    });

    // Recompute the "jobs that day" counts when date or staff change.
    effect(() => {
      const jobDate = this.form.controls.jobDate.value;
      const staffIds = this.staff().map((s) => s.id);
      untracked(() => {
        if (!jobDate || staffIds.length === 0) return;
        void this.loadDayCounts(jobDate, staffIds);
      });
    });

    // The form's jobDate change needs to trigger the effect above; without
    // this, reactive forms only emit through valueChanges.
    this.form.controls.jobDate.valueChanges.subscribe(() =>
      this.form.controls.jobDate.updateValueAndValidity({ emitEvent: false, onlySelf: true }),
    );
  }

  protected showError(control: ReturnType<typeof this.formControl>): boolean {
    return control.touched && control.invalid;
  }

  protected windowError(): boolean {
    return (
      this.form.errors?.['windowOutOfOrder'] === true &&
      (this.form.controls.windowEnd.touched || this.form.controls.windowStart.touched)
    );
  }

  protected formControl(name: string) {
    return this.form.get(name)!;
  }

  protected staffOptionLabel(user: UserDto): string {
    const n = this.dayCounts()[user.id] ?? 0;
    return `${user.fullName} · ${n} job${n === 1 ? '' : 's'} that day`;
  }

  protected cancel(): string[] {
    return ['/jobs'];
  }

  protected keepEditing(): void {
    this.conflict.set(null);
  }

  protected async reloadLatest(): Promise<void> {
    const id = this.jobId();
    if (id === null) return;
    this.conflict.set(null);
    await this.loadJob(id);
    this.snack.success('Loaded the latest version');
  }

  protected async submit(): Promise<void> {
    this.form.markAllAsTouched();
    this.bannerErrors.set([]);
    if (this.form.invalid || this.submitting()) return;
    this.submitting.set(true);
    try {
      const input = formValueToCreate(this.form.getRawValue());
      const editing = this.jobId();
      const existing = this.job();
      let saved: JobDto;
      if (editing !== null && existing) {
        saved = await firstValueFrom(
          this.jobs.update(editing, { ...input, version: existing.version }),
        );
      } else {
        saved = await firstValueFrom(this.jobs.create(input));
      }
      this.snack.success(`Job "${saved.title}" saved`);
      await this.router.navigate(['/jobs']);
    } catch (error) {
      this.handleError(error);
    } finally {
      this.submitting.set(false);
    }
  }

  private handleError(error: unknown): void {
    if (!(error instanceof HttpErrorResponse)) {
      this.bannerErrors.set(['Something went wrong. Try again.']);
      return;
    }
    const problem = (error.error ?? {}) as ProblemDetails & {
      current?: {
        assignedTo?: { id: number; fullName: string } | null;
        lastChange?: { changedBy: string; changedAt: string; note: string | null } | null;
      };
    };
    if (error.status === 409 && problem.code === 'CONCURRENT_MODIFICATION') {
      this.conflict.set(this.conflictInfoFrom(problem));
      return;
    }
    if (error.status === 400) {
      this.bannerErrors.set(applyServerErrors(this.form, problem));
      return;
    }
    this.bannerErrors.set([problem.detail ?? 'Something went wrong. Try again.']);
  }

  private conflictInfoFrom(
    problem: ProblemDetails & {
      current?: {
        assignedTo?: { id: number; fullName: string } | null;
        lastChange?: { changedBy: string; changedAt: string; note: string | null } | null;
      };
    },
  ): ConflictInfo {
    const last = problem.current?.lastChange ?? null;
    const assigned = problem.current?.assignedTo ?? null;
    const action = assigned
      ? `assigned it to ${assigned.fullName}.`
      : last?.note
        ? `${last.note.toLowerCase()}.`
        : 'edited this job.';
    return {
      actor: last?.changedBy ?? null,
      action,
      at: last?.changedAt ?? null,
    };
  }

  private async loadReferenceData(): Promise<void> {
    try {
      const [sitesPage, staffPage] = await Promise.all([
        firstValueFrom(this.sitesApi.list({ pageSize: 100 })),
        firstValueFrom(this.usersApi.list({ pageSize: 100 })),
      ]);
      const customersById = new Map<number, string>();
      // Each site DTO carries only customerId; the customer name comes from the
      // sites endpoint once it returns embedded customers (api-contract §Sites)
      // or, failing that, the site's own name is enough as a label.
      const options: SiteOption[] = sitesPage.items.map((s) => ({
        ...s,
        customerName: customersById.get(s.customerId) ?? '',
      }));
      this.sites.set(options);
      this.staff.set(staffPage.items.filter((u) => u.isActive && u.role === 'FieldStaff'));
    } catch {
      this.snack.error('Could not load customers or staff.');
    }
  }

  private async loadJob(id: number): Promise<void> {
    try {
      const job = await firstValueFrom(this.jobs.getById(id));
      this.job.set(job);
      this.form.patchValue(dtoToFormValue(job), { emitEvent: true });
      if (job.status !== JobStatus.Created && job.status !== JobStatus.Assigned) {
        // Only Created/Assigned jobs are editable per api-contract §Jobs.
        this.form.disable({ emitEvent: false });
      }
    } catch {
      this.snack.error('Could not load the job.');
    }
  }

  private async loadDayCounts(jobDate: string, staffIds: number[]): Promise<void> {
    try {
      const results = await Promise.all(
        staffIds.map((id) => {
          const q: JobsQuery = {
            from: jobDate,
            to: jobDate,
            assignedTo: id,
            pageSize: 1,
          };
          return firstValueFrom(this.jobs.list(q)).then((page) => [id, page.totalCount] as const);
        }),
      );
      const counts: Record<number, number> = {};
      for (const [id, n] of results) counts[id] = n;
      this.dayCounts.set(counts);
    } catch {
      /* day-count hint is nice-to-have; silently ignore */
    }
  }
}
