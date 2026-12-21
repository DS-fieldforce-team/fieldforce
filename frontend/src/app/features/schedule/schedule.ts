import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { JobsApi } from '../../core/api/jobs.api';
import { JobDto, JobStatus, ScheduleDto, UserRef } from '../../core/api/models';
import { UsersApi } from '../../core/api/users.api';
import { AssignDialogService } from '../jobs/detail/assign-dialog/assign-dialog';
import { AsyncState, AsyncStateValue } from '../../shared/async-state/async-state';
import { SnackbarService } from '../../shared/snackbar/snackbar.service';
import {
  DAY_END_HOUR,
  DAY_START_HOUR,
  HOUR_SLOTS,
  PillPosition,
  ScheduleView,
  formatDayLabel,
  parseView,
  pillLabel,
  pillPosition,
  todayIso,
} from './schedule.helpers';
import {
  formatDayShort,
  formatWeekLabel,
  groupByDay,
  isWeekend,
  shiftByView,
  weekRange,
} from './week.helpers';

interface PillVM {
  job: JobDto;
  label: string;
  position: PillPosition;
  statusClass: string;
  overdue: boolean;
}

interface WeekDay {
  iso: string;
  label: string;
  weekend: boolean;
}

interface WeekRowVM {
  user: UserRef | null;
  initials: string;
  isUnassigned: boolean;
  cells: { day: WeekDay; pills: PillVM[] }[];
}

/** S4 Schedule — docs/diagrams/wireframes/05-schedule-day.png and 06-schedule-week.png. */
@Component({
  selector: 'app-schedule',
  imports: [AsyncState, RouterLink],
  templateUrl: './schedule.html',
  styleUrl: './schedule.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Schedule {
  private readonly jobsApi = inject(JobsApi);
  private readonly usersApi = inject(UsersApi);
  private readonly assignSvc = inject(AssignDialogService);
  private readonly snackbar = inject(SnackbarService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  private readonly queryParams = toSignal(this.route.queryParamMap, { requireSync: true });

  protected readonly date = computed(() => this.queryParams().get('date') ?? todayIso());
  protected readonly view = computed<ScheduleView>(() => parseView(this.queryParams().get('view')));
  protected readonly dayLabel = computed(() => formatDayLabel(this.date()));
  protected readonly weekMeta = computed(() => weekRange(this.date()));
  protected readonly weekLabel = computed(() => {
    const r = this.weekMeta();
    return formatWeekLabel(r.from, r.to);
  });
  protected readonly headerLabel = computed(() =>
    this.view() === 'week' ? this.weekLabel() : this.dayLabel(),
  );
  protected readonly weekDays = computed<WeekDay[]>(() =>
    this.weekMeta().days.map((iso) => ({
      iso,
      label: formatDayShort(iso),
      weekend: isWeekend(iso),
    })),
  );

  protected readonly schedule = signal<ScheduleDto | null>(null);
  protected readonly state = signal<AsyncStateValue>('loading');
  protected readonly working = signal(false);
  protected readonly staffCache = signal<UserRef[]>([]);

  protected readonly hours = HOUR_SLOTS;

  protected readonly unassignedPills = computed(() =>
    (this.schedule()?.unassigned ?? []).map((j) => this.toPill(j)),
  );

  protected readonly staffRows = computed(() =>
    (this.schedule()?.staff ?? []).map((row) => ({
      user: row.user,
      initials: initials(row.user.fullName),
      pills: row.jobs.map((j) => this.toPill(j)),
    })),
  );

  /** Week-view model: unassigned on top (only if any), then one row per staff. */
  protected readonly weekRows = computed<WeekRowVM[]>(() => {
    const rows: WeekRowVM[] = [];
    const days = this.weekDays();
    const sch = this.schedule();
    if (!sch) return rows;
    if (sch.unassigned.length > 0) {
      const grouped = groupByDay(
        sch.unassigned,
        days.map((d) => d.iso),
      );
      rows.push({
        user: null,
        initials: '',
        isUnassigned: true,
        cells: days.map((day) => ({ day, pills: grouped[day.iso].map((j) => this.toPill(j)) })),
      });
    }
    for (const staffRow of sch.staff) {
      const grouped = groupByDay(
        staffRow.jobs,
        days.map((d) => d.iso),
      );
      rows.push({
        user: staffRow.user,
        initials: initials(staffRow.user.fullName),
        isUnassigned: false,
        cells: days.map((day) => ({ day, pills: grouped[day.iso].map((j) => this.toPill(j)) })),
      });
    }
    return rows;
  });

  protected readonly unassignedCount = computed(() => this.schedule()?.unassigned.length ?? 0);

  constructor() {
    effect(() => {
      const d = this.date();
      const v = this.view();
      untracked(() => void this.load(d, v));
    });
  }

  protected shift(direction: 1 | -1): void {
    this.setDate(shiftByView(this.date(), this.view(), direction));
  }

  protected goToday(): void {
    this.setDate(todayIso());
  }

  protected setView(v: ScheduleView): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { view: v === 'day' ? null : 'week' },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  protected retry(): void {
    void this.load(this.date(), this.view());
  }

  protected async onPillClick(pill: PillVM, assigned: boolean): Promise<void> {
    if (!assigned) {
      await this.assignFromPill(pill);
      return;
    }
    void this.router.navigate(['/jobs', pill.job.id]);
  }

  protected async assignFromPill(pill: PillVM): Promise<void> {
    await this.ensureStaff();
    const staffId = await this.assignSvc.pick({
      title: `Assign "${pill.job.title}"`,
      staff: this.staffCache(),
      currentAssigneeId: pill.job.assignedTo?.id ?? null,
      confirmLabel: 'Assign',
    });
    if (staffId === null) return;
    this.working.set(true);
    try {
      await firstValueFrom(
        this.jobsApi.assign(pill.job.id, { staffId, version: pill.job.version }),
      );
      this.snackbar.success('Job assigned.');
      await this.load(this.date(), this.view());
    } catch (error) {
      const problem = error instanceof HttpErrorResponse ? error.error : null;
      const detail = typeof problem?.detail === 'string' ? problem.detail : 'Could not assign.';
      this.snackbar.error(detail);
    } finally {
      this.working.set(false);
    }
  }

  private setDate(iso: string): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { date: iso === todayIso() ? null : iso },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  private async load(date: string, view: ScheduleView): Promise<void> {
    this.state.set('loading');
    try {
      const range = view === 'week' ? weekRange(date) : { from: date, to: date };
      const schedule = await firstValueFrom(
        this.jobsApi.getSchedule({ from: range.from, to: range.to }),
      );
      this.schedule.set(schedule);
      this.state.set('ready');
    } catch {
      this.state.set('error');
    }
  }

  private async ensureStaff(): Promise<void> {
    if (this.staffCache().length > 0) return;
    try {
      const page = await firstValueFrom(this.usersApi.list({ pageSize: 100 }));
      this.staffCache.set(page.items.filter((u) => u.isActive && u.role === 'FieldStaff'));
    } catch {
      this.staffCache.set((this.schedule()?.staff ?? []).map((r) => r.user));
    }
  }

  private toPill(job: JobDto): PillVM {
    return {
      job,
      label: pillLabel(job),
      position: pillPosition(job.windowStart, job.windowEnd, DAY_START_HOUR, DAY_END_HOUR),
      statusClass: `pill--${job.status.toLowerCase()}`,
      overdue: job.isOverdue && job.status !== JobStatus.Completed,
    };
  }
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).slice(0, 2);
  return parts.map((p) => p[0]?.toUpperCase() ?? '').join('');
}
