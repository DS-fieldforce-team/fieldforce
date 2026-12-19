import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { DashboardAttentionDto, DashboardSummaryDto, JobDto, JobStatus } from '../models';
import { DashboardApi } from '../dashboard.api';
import { MockStore } from './mock-store';

@Injectable()
export class MockDashboardApi extends DashboardApi {
  private readonly store = inject(MockStore);

  summary(date?: string): Observable<DashboardSummaryDto> {
    const day = date ?? todayIso();
    const jobsForDay = this.store.jobs.filter((j) => j.jobDate === day);
    return of({
      completedToday: jobsForDay.filter((j) => j.status === JobStatus.Completed).length,
      inProgress: jobsForDay.filter((j) => j.status === JobStatus.Started).length,
      overdue: jobsForDay.filter((j) => isOverdue(j, day)).length,
      unassigned: jobsForDay.filter((j) => j.assignedTo === null).length,
    });
  }

  attention(date?: string): Observable<DashboardAttentionDto> {
    const day = date ?? todayIso();
    const jobsForDay = this.store.jobs.filter((j) => j.jobDate === day).map((j) => this.clone(j));
    return of({
      overdue: jobsForDay.filter((j) => isOverdue(j, day)),
      unassigned: jobsForDay.filter((j) => j.assignedTo === null),
    });
  }

  private clone(job: JobDto): JobDto {
    return {
      ...job,
      site: { ...job.site, customer: { ...job.site.customer } },
      assignedTo: job.assignedTo ? { ...job.assignedTo } : null,
    };
  }
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

function isOverdue(job: JobDto, today: string): boolean {
  if (job.status === JobStatus.Completed || job.status === JobStatus.Failed) return false;
  return job.jobDate < today;
}
