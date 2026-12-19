import { DatePipe, DOCUMENT } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  ViewEncapsulation,
  afterNextRender,
  effect,
  inject,
  computed,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  distinctUntilChanged,
  fromEvent,
  map,
  merge,
  startWith,
  switchMap,
  timer,
} from 'rxjs';
import { LocationsApi } from '../../core/api/locations.api';
import { CurrentLocationDto } from '../../core/api/models';
import { AsyncState, AsyncStateValue } from '../../shared/async-state/async-state';
import { StaffMap, initials } from './staff-map';
import { timeAgo } from './time-ago';

/** How often the map asks for new positions while the tab is visible (ADR-0005). */
export const POLL_INTERVAL_SECONDS = 15;
const MS_PER_SECOND = 1000;

/** Live map (S8): where on-duty staff are and which job each has Started. */
@Component({
  selector: 'app-live-map',
  imports: [AsyncState, DatePipe],
  templateUrl: './live-map.html',
  styleUrl: './live-map.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  // The markers and popups are created by Leaflet outside this template, so their styles must reach them.
  encapsulation: ViewEncapsulation.None,
})
export class LiveMap {
  private readonly locations = inject(LocationsApi);
  private readonly document = inject(DOCUMENT);
  private readonly mapHost = viewChild.required<ElementRef<HTMLElement>>('map');
  private readonly refresh = new Subject<void>();
  private readonly staffMap = signal<StaffMap | null>(null);

  protected readonly pollSeconds = POLL_INTERVAL_SECONDS;
  protected readonly positions = signal<CurrentLocationDto[]>([]);
  protected readonly loading = signal(true);
  protected readonly failed = signal(false);
  /** When the positions on screen were fetched; "seen … ago" is measured from this. */
  protected readonly updatedAt = signal<Date | null>(null);
  protected readonly initials = initials;
  /** Error only when there is nothing to show; with older positions on screen the header says "Not live". */
  protected readonly listState = computed<AsyncStateValue>(() => {
    if (this.loading()) return 'loading';
    if (this.positions().length > 0) return 'ready';
    return this.failed() ? 'error' : 'empty';
  });

  constructor() {
    this.poll();
    afterNextRender(() => this.staffMap.set(new StaffMap(this.mapHost().nativeElement)));
    effect(() => this.staffMap()?.update(this.positions(), this.updatedAt() ?? new Date()));
    inject(DestroyRef).onDestroy(() => this.staffMap()?.destroy());
  }

  protected seen(position: CurrentLocationDto): string {
    return timeAgo(position.recordedAt, this.updatedAt() ?? new Date());
  }

  /** Try again now, after a failed load. */
  protected retry(): void {
    if (this.updatedAt() === null) this.loading.set(true);
    this.refresh.next();
  }

  /** Fetch now and then every POLL_INTERVAL_SECONDS, but only while the tab is visible. */
  private poll(): void {
    const visible = () => this.document.visibilityState === 'visible';
    fromEvent(this.document, 'visibilitychange')
      .pipe(
        map(visible),
        startWith(visible()),
        distinctUntilChanged(),
        switchMap((isVisible) =>
          isVisible ? merge(timer(0, POLL_INTERVAL_SECONDS * MS_PER_SECOND), this.refresh) : EMPTY,
        ),
        switchMap(() =>
          this.locations.current().pipe(
            catchError(() => {
              this.failed.set(true);
              this.loading.set(false);
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((positions) => {
        this.positions.set(positions);
        this.updatedAt.set(new Date());
        this.failed.set(false);
        this.loading.set(false);
      });
  }
}
