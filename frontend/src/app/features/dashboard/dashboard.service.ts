import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';

export type JobStatus = 'Created' | 'Assigned' | 'Started' | 'Completed' | 'Failed';
export type JobPriority = 'Low' | 'Normal' | 'High' | 'Urgent';
export type AttentionReason = 'overdue' | 'unassigned';

/** The four counters (docs/specification.md §8). */
export interface DashboardSummary {
  completedToday: number;
  inProgress: number;
  overdue: number;
  unassigned: number;
}

/** One overdue or unassigned job (docs/api-contract.md, Dashboard). */
export interface AttentionJob {
  id: number;
  title: string;
  siteName: string;
  /** YYYY-MM-DD */
  jobDate: string;
  /** HH:MM */
  windowStart: string;
  /** HH:MM */
  windowEnd: string;
  status: JobStatus;
  priority: JobPriority;
  assignedTo: { id: number; fullName: string } | null;
  reason: AttentionReason;
}

/** The first jobs that need attention and how many there are in all. */
export interface AttentionList {
  items: AttentionJob[];
  totalCount: number;
}

export type DashboardLoadState = 'loading' | 'ready' | 'error';

/** The business day the server reports on (Asia/Karachi), as YYYY-MM-DD. */
export function todayInKarachi(now: Date = new Date()): string {
  // The en-CA locale formats dates as YYYY-MM-DD.
  return now.toLocaleDateString('en-CA', { timeZone: 'Asia/Karachi' });
}

/** Fetches and holds what the dashboard shows. */
@Injectable({ providedIn: 'root' })
export class DashboardService {
  private readonly http = inject(HttpClient);

  readonly summary = signal<DashboardSummary | null>(null);
  readonly attention = signal<AttentionList | null>(null);
  readonly state = signal<DashboardLoadState>('loading');

  /** Load the counters and the attention list for one day; any failure sets the error state. */
  async load(date: string): Promise<void> {
    this.state.set('loading');
    const params = new HttpParams().set('date', date);
    try {
      const [summary, attention] = await Promise.all([
        firstValueFrom(
          this.http.get<DashboardSummary>(`${environment.apiBaseUrl}/dashboard/summary`, {
            params,
          }),
        ),
        firstValueFrom(
          this.http.get<AttentionList>(`${environment.apiBaseUrl}/dashboard/attention`, {
            params,
          }),
        ),
      ]);
      this.summary.set(summary);
      this.attention.set(attention);
      this.state.set('ready');
    } catch {
      this.state.set('error');
    }
  }
}
