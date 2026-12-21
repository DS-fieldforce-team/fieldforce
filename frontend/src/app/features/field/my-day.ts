import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  HostListener,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Outbox } from './outbox';
import { JobDetail } from './job-detail';
import { LocationBanner } from './location-banner';
import { Priority } from '../../core/api/models';
import { AsyncState, StatusChip } from '../../shared';
import { MyDayService } from './my-day.service';

/** Field staff landing screen. */
@Component({
  selector: 'app-my-day',
  imports: [JobDetail, DatePipe, AsyncState, StatusChip, LocationBanner],
  providers: [MyDayService, Outbox],
  templateUrl: './my-day.html',
  styleUrl: './my-day.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MyDay {
  protected readonly day = inject(MyDayService);
  protected readonly pending = signal(false);
  protected readonly high = Priority.High;
  protected readonly offline = signal(!navigator.onLine);
  protected readonly selected = signal<number | null>(null);

  protected readonly detail = computed(() =>
    this.day.jobs().find((job) => job.id === this.selected()),
  );
  @HostListener('window:online')
  @HostListener('window:offline')
  protected updateNetwork(): void {
    this.offline.set(!navigator.onLine);
  }
}
