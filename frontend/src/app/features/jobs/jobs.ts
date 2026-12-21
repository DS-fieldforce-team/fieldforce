import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { debounceTime, distinctUntilChanged, firstValueFrom } from 'rxjs';
import { JobDto, JobStatus, UserRef } from '../../core/api/models';
import { JobsApi, JobsQuery } from '../../core/api/jobs.api';
import { PagedResult } from '../../core/api/paged';
import { UsersApi } from '../../core/api/users.api';
import { AsyncState, AsyncStateValue } from '../../shared/async-state/async-state';
import { PriorityBadge } from '../../shared/priority-badge/priority-badge';
import { StatusChip } from '../../shared/status-chip/status-chip';
import {
  DEFAULT_RANGE,
  EMPTY_FILTERS,
  JobsFilters,
  RANGE_LABELS,
  RANGE_PRESETS,
  RangePreset,
  filtersFromParams,
  formatRangeLabel,
  formatWhen,
  paramsFromFilters,
  effectiveRange,
  rangeFromPreset,
} from './jobs.helpers';

const PAGE_SIZE = 20;

/** Jobs list (S5) — docs/diagrams/wireframes/07-job-list.png. Admin + Planner. */
@Component({
  selector: 'app-jobs',
  imports: [AsyncState, PriorityBadge, ReactiveFormsModule, RouterLink, StatusChip],
  templateUrl: './jobs.html',
  styleUrl: './jobs.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Jobs {
  private readonly api = inject(JobsApi);
  private readonly users = inject(UsersApi);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  private readonly queryParams = toSignal(this.route.queryParamMap, {
    requireSync: true,
  });

  protected readonly filters = computed<JobsFilters>(() => {
    const qp = this.queryParams();
    const plain: Record<string, string | null> = {};
    for (const key of qp.keys) plain[key] = qp.get(key);
    return filtersFromParams(plain);
  });

  protected readonly result = signal<PagedResult<JobDto> | null>(null);
  protected readonly state = signal<AsyncStateValue>('loading');
  protected readonly staff = signal<UserRef[]>([]);

  protected readonly searchControl = new FormControl('', { nonNullable: true });

  protected readonly rangePresets = RANGE_PRESETS;
  protected readonly rangeLabels = RANGE_LABELS;
  protected readonly jobStatuses = Object.values(JobStatus) as JobStatus[];

  protected readonly rangeLabel = computed(() => formatRangeLabel(effectiveRange(this.filters())));
  protected readonly hasCustomRange = computed(() => !!(this.filters().from || this.filters().to));
  protected readonly totalPages = computed(() => {
    const r = this.result();
    return r ? Math.max(1, Math.ceil(r.totalCount / r.pageSize)) : 1;
  });

  constructor() {
    const destroyRef = inject(DestroyRef);

    // Debounced search → URL.
    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed(destroyRef))
      .subscribe((value) => this.patchFilters({ q: value, page: 1 }));

    // Mirror the URL's q into the control on first load and on Clear.
    effect(() => {
      const q = this.filters().q;
      if (this.searchControl.value !== q) this.searchControl.setValue(q, { emitEvent: false });
    });

    // Fetch jobs whenever the filter signal changes.
    effect(() => {
      const f = this.filters();
      untracked(() => void this.reload(f));
    });

    void this.loadStaff();
  }

  protected onRangeChange(preset: RangePreset): void {
    // Picking a preset replaces a range that came from a dashboard link.
    this.patchFilters({ range: preset, from: null, to: null, page: 1 });
  }

  protected onOverdueChange(overdue: boolean): void {
    this.patchFilters({ overdue, page: 1 });
  }

  protected onStatusChange(status: string): void {
    this.patchFilters({ status: (status as JobStatus) || '', page: 1 });
  }

  protected onStaffChange(value: string): void {
    if (value === '') this.patchFilters({ assignedTo: null, unassigned: false, page: 1 });
    else if (value === 'unassigned')
      this.patchFilters({ assignedTo: null, unassigned: true, page: 1 });
    else this.patchFilters({ assignedTo: Number(value), unassigned: false, page: 1 });
  }

  protected clearFilters(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {},
      replaceUrl: true,
    });
  }

  protected prevPage(): void {
    this.patchFilters({ page: Math.max(1, this.filters().page - 1) });
  }

  protected nextPage(): void {
    this.patchFilters({ page: Math.min(this.totalPages(), this.filters().page + 1) });
  }

  protected retry(): void {
    void this.reload(this.filters());
  }

  protected formatWhen(job: JobDto): string {
    return formatWhen(job.jobDate, job.windowStart, job.windowEnd);
  }

  protected staffValue(): string {
    const f = this.filters();
    if (f.unassigned) return 'unassigned';
    return f.assignedTo !== null ? String(f.assignedTo) : '';
  }

  private patchFilters(patch: Partial<JobsFilters>): void {
    const merged: JobsFilters = { ...this.filters(), ...patch };
    const params = paramsFromFilters(merged);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: params,
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  private async loadStaff(): Promise<void> {
    try {
      const page = await firstValueFrom(this.users.list({ pageSize: 100 }));
      this.staff.set(page.items.filter((u) => u.isActive && u.role === 'FieldStaff'));
      return;
    } catch {
      /* /users is Admin only: a Planner gets 403, so read the staff from the schedule */
    }
    try {
      const today = rangeFromPreset('today');
      const schedule = await firstValueFrom(
        this.api.getSchedule({ from: today.from ?? '', to: today.to ?? '' }),
      );
      this.staff.set(schedule.staff.map((row) => row.user));
    } catch {
      /* staff dropdown will be empty; filter still works by Unassigned / All */
    }
  }

  private async reload(filters: JobsFilters): Promise<void> {
    this.state.set('loading');
    try {
      const range = effectiveRange(filters);
      const query: JobsQuery = {
        page: filters.page,
        pageSize: PAGE_SIZE,
        from: range.from ?? undefined,
        to: range.to ?? undefined,
        status: filters.status || undefined,
        assignedTo: filters.assignedTo ?? undefined,
        unassigned: filters.unassigned || undefined,
        overdue: filters.overdue || undefined,
      };
      let page = await firstValueFrom(this.api.list(query));

      // Server does not search by title; narrow client-side when there is a q.
      if (filters.q.trim()) {
        const needle = filters.q.toLowerCase();
        const matched = page.items.filter(
          (j) =>
            j.title.toLowerCase().includes(needle) || j.site.name.toLowerCase().includes(needle),
        );
        page = { ...page, items: matched, totalCount: matched.length };
      }

      this.result.set(page);
      this.state.set(page.items.length === 0 ? 'empty' : 'ready');
    } catch {
      this.state.set('error');
    }
  }

  protected readonly defaultRange = DEFAULT_RANGE;
  protected readonly isEmptyFilters = computed(() => {
    const f = this.filters();
    return (
      f.q === EMPTY_FILTERS.q &&
      f.range === EMPTY_FILTERS.range &&
      f.status === EMPTY_FILTERS.status &&
      f.assignedTo === EMPTY_FILTERS.assignedTo &&
      f.unassigned === EMPTY_FILTERS.unassigned &&
      f.overdue === EMPTY_FILTERS.overdue &&
      f.from === EMPTY_FILTERS.from &&
      f.to === EMPTY_FILTERS.to &&
      f.page === EMPTY_FILTERS.page
    );
  });
}
