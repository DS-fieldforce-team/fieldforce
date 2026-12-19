import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, HostListener, inject, signal } from '@angular/core';
import { Priority } from '../../core/api/models';
import { AsyncState, StatusChip } from '../../shared';
import { LocationBanner } from './location-banner';
import { MyDayService } from './my-day.service';

/** Field staff landing screen. */
@Component({
  selector: 'app-my-day',
  imports: [DatePipe, AsyncState, StatusChip, LocationBanner],
  providers: [MyDayService],
  templateUrl: './my-day.html',
  styleUrl: './my-day.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MyDay {
  protected readonly day = inject(MyDayService);
  protected readonly high = Priority.High;
  protected readonly offline = signal(!navigator.onLine);
  protected viewCurrent(id: number): void {
    const card = document.getElementById('job-' + id);
    card?.focus();
    card?.scrollIntoView({ block: 'center' });
  }

  @HostListener('window:online')
  @HostListener('window:offline')
  protected updateNetwork(): void {
    this.offline.set(!navigator.onLine);
  }
}
