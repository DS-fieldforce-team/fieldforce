import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import {
  JobCreate,
  JobDto,
  JobHistoryEntry,
  JobStatus,
  JobStatusResult,
  JobUpdate,
  Priority,
  ScheduleDto,
  SiteWithCustomerDto,
  UserDto,
} from '../models';
import { PagedResult, applyPaging } from '../paged';
import {
  AssignInput,
  FailInput,
  JobsApi,
  JobsQuery,
  ScheduleQuery,
  StatusActionInput,
  UnassignInput,
} from '../jobs.api';
import { problem } from './mock-errors';
import { MockStore } from './mock-store';

@Injectable()
export class MockJobsApi extends JobsApi {
  private readonly store = inject(MockStore);

  list(query: JobsQuery): Observable<PagedResult<JobDto>> {
    if (query.assignedTo !== undefined && query.unassigned) {
      return problem(400, 'VALIDATION_FAILED', 'assignedTo and unassigned cannot be combined.');
    }
    const filtered = this.store.jobs
      .filter((j) => (query.from ? j.jobDate >= query.from : true))
      .filter((j) => (query.to ? j.jobDate <= query.to : true))
      .filter((j) => (query.status ? j.status === query.status : true))
      .filter((j) => (query.assignedTo ? j.assignedTo?.id === query.assignedTo : true))
      .filter((j) => (query.unassigned ? j.assignedTo === null : true))
      .map((j) => this.clone(j))
      .sort(
        (a, b) =>
          a.jobDate.localeCompare(b.jobDate) ||
          a.windowStart.localeCompare(b.windowStart) ||
          a.id - b.id,
      );
    return of(applyPaging(filtered, query));
  }

  getSchedule(query: ScheduleQuery): Observable<ScheduleDto> {
    const inRange = this.store.jobs
      .filter((j) => j.jobDate >= query.from && j.jobDate <= query.to)
      .map((j) => this.clone(j));
    const unassigned = inRange.filter((j) => j.assignedTo === null);
    const activeStaff = this.store.users.filter((u) => u.role === 'FieldStaff' && u.isActive);
    const staff = activeStaff.map((user) => ({
      user: { id: user.id, fullName: user.fullName },
      jobs: inRange
        .filter((j) => j.assignedTo?.id === user.id)
        .sort(
          (a, b) =>
            a.jobDate.localeCompare(b.jobDate) || a.windowStart.localeCompare(b.windowStart),
        ),
    }));
    return of({ unassigned, staff });
  }

  getMine(date: string): Observable<JobDto[]> {
    // No caller context in mocks — show one field user's day (seeded Usman).
    const CALLER_ID = 3;
    const jobs = this.store.jobs
      .filter((j) => j.assignedTo?.id === CALLER_ID && j.jobDate === date)
      .map((j) => this.clone(j))
      .sort(
        (a, b) =>
          a.windowStart.localeCompare(b.windowStart) ||
          comparePriority(a.priority, b.priority) ||
          a.id - b.id,
      );
    return of(jobs);
  }

  getById(id: number): Observable<JobDto> {
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    return of(this.clone(job));
  }

  create(input: JobCreate): Observable<JobDto> {
    const site = this.store.sites.find((s) => s.id === input.siteId);
    if (!site) {
      return problem(400, 'VALIDATION_FAILED', 'Check the fields.', {
        errors: { siteId: ['Unknown site.'] },
      });
    }
    if (input.windowEnd <= input.windowStart) {
      return problem(400, 'VALIDATION_FAILED', 'Check the fields.', {
        errors: { windowEnd: ['Must be later than windowStart.'] },
      });
    }
    const assignee = input.assignedTo ? this.findStaff(input.assignedTo) : null;
    if (input.assignedTo && !assignee) {
      return problem(400, 'VALIDATION_FAILED', 'Check the fields.', {
        errors: { assignedTo: ['Not an active FieldStaff.'] },
      });
    }
    const created: JobDto = {
      id: this.store.newJobId(),
      title: input.title,
      description: input.description,
      site: this.siteWithCustomer(input.siteId),
      jobDate: input.jobDate,
      windowStart: input.windowStart,
      windowEnd: input.windowEnd,
      priority: input.priority,
      assignedTo: assignee ? { id: assignee.id, fullName: assignee.fullName } : null,
      status: assignee ? JobStatus.Assigned : JobStatus.Created,
      failureReason: null,
      isOverdue: false,
      version: 1,
    };
    this.store.jobs.push(created);
    this.appendHistory(created.id, null, created.status, 'Sana Planner', null);
    return of(this.clone(created));
  }

  update(id: number, input: JobUpdate): Observable<JobDto> {
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Created && job.status !== JobStatus.Assigned) {
      return problem(409, 'INVALID_TRANSITION', 'Only Created or Assigned jobs can be edited.');
    }
    const concurrency = this.checkVersion(job, input.version);
    if (concurrency) return concurrency;
    const site = this.store.sites.find((s) => s.id === input.siteId);
    if (!site) return problem(400, 'VALIDATION_FAILED', 'Unknown site.');
    job.title = input.title;
    job.description = input.description;
    job.site = this.siteWithCustomer(input.siteId);
    job.jobDate = input.jobDate;
    job.windowStart = input.windowStart;
    job.windowEnd = input.windowEnd;
    job.priority = input.priority;
    job.version += 1;
    return of(this.clone(job));
  }

  remove(id: number): Observable<void> {
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Created) {
      return problem(409, 'INVALID_TRANSITION', 'Only Created jobs can be deleted.');
    }
    const index = this.store.jobs.indexOf(job);
    this.store.jobs.splice(index, 1);
    return of(void 0);
  }

  getHistory(id: number): Observable<JobHistoryEntry[]> {
    if (!this.store.jobs.some((j) => j.id === id)) {
      return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    }
    const history = this.store.history.get(id) ?? [];
    return of(history.map((h) => ({ ...h })));
  }

  assign(id: number, input: AssignInput): Observable<JobStatusResult> {
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Created && job.status !== JobStatus.Assigned) {
      return problem(409, 'INVALID_TRANSITION', `Cannot assign a ${job.status} job.`, {
        current: this.currentSummary(job),
      });
    }
    const concurrency = this.checkVersion(job, input.version);
    if (concurrency) return concurrency;
    const staff = this.findStaff(input.staffId);
    if (!staff) {
      return problem(400, 'VALIDATION_FAILED', 'Check the fields.', {
        errors: { staffId: ['Not an active FieldStaff.'] },
      });
    }
    const oldStatus = job.status;
    job.assignedTo = { id: staff.id, fullName: staff.fullName };
    job.status = JobStatus.Assigned;
    job.version += 1;
    this.appendHistory(
      job.id,
      oldStatus,
      job.status,
      'Sana Planner',
      `Assigned to ${staff.fullName}`,
    );
    return of({ id: job.id, status: job.status, failureReason: job.failureReason });
  }

  unassign(id: number, input: UnassignInput): Observable<JobStatusResult> {
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Assigned) {
      return problem(409, 'INVALID_TRANSITION', `Cannot unassign a ${job.status} job.`, {
        current: this.currentSummary(job),
      });
    }
    const concurrency = this.checkVersion(job, input.version);
    if (concurrency) return concurrency;
    job.assignedTo = null;
    job.status = JobStatus.Created;
    job.version += 1;
    this.appendHistory(job.id, JobStatus.Assigned, JobStatus.Created, 'Sana Planner', null);
    return of({ id: job.id, status: job.status, failureReason: job.failureReason });
  }

  start(id: number, input: StatusActionInput): Observable<JobStatusResult> {
    // Mocks don't simulate the idempotency replay the real backend performs.
    void input;
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Assigned) {
      return problem(409, 'INVALID_TRANSITION', `Cannot start a ${job.status} job.`);
    }
    job.status = JobStatus.Started;
    job.version += 1;
    this.appendHistory(
      job.id,
      JobStatus.Assigned,
      JobStatus.Started,
      job.assignedTo?.fullName ?? 'Field',
      null,
    );
    return of({ id: job.id, status: job.status, failureReason: job.failureReason });
  }

  complete(id: number, input: StatusActionInput): Observable<JobStatusResult> {
    void input;
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Started) {
      return problem(409, 'INVALID_TRANSITION', `Cannot complete a ${job.status} job.`);
    }
    if (!this.store.reports.has(job.id)) {
      return problem(400, 'VALIDATION_FAILED', 'A report is required before completing.');
    }
    job.status = JobStatus.Completed;
    job.version += 1;
    this.appendHistory(
      job.id,
      JobStatus.Started,
      JobStatus.Completed,
      job.assignedTo?.fullName ?? 'Field',
      null,
    );
    return of({ id: job.id, status: job.status, failureReason: job.failureReason });
  }

  fail(id: number, input: FailInput): Observable<JobStatusResult> {
    const job = this.require(id);
    if (!job) return problem(404, 'NOT_FOUND', `Job ${id} not found`);
    if (job.status !== JobStatus.Started) {
      return problem(409, 'INVALID_TRANSITION', `Cannot fail a ${job.status} job.`);
    }
    if (!input.reason || input.reason.trim().length < 5) {
      return problem(400, 'VALIDATION_FAILED', 'Reason must be at least 5 characters.', {
        errors: { reason: ['At least 5 characters.'] },
      });
    }
    job.status = JobStatus.Failed;
    job.failureReason = input.reason.trim();
    job.version += 1;
    this.appendHistory(
      job.id,
      JobStatus.Started,
      JobStatus.Failed,
      job.assignedTo?.fullName ?? 'Field',
      job.failureReason,
    );
    return of({ id: job.id, status: job.status, failureReason: job.failureReason });
  }

  private require(id: number): JobDto | undefined {
    return this.store.jobs.find((j) => j.id === id);
  }

  private findStaff(id: number): UserDto | undefined {
    return this.store.users.find((u) => u.id === id && u.role === 'FieldStaff' && u.isActive);
  }

  private checkVersion(job: JobDto, version: number): Observable<never> | null {
    if (job.version === version) return null;
    return problem(
      409,
      'CONCURRENT_MODIFICATION',
      'The job was changed since you last loaded it.',
      {
        current: this.currentSummary(job),
      },
    );
  }

  private currentSummary(job: JobDto): Record<string, unknown> {
    const last = this.store.history.get(job.id)?.at(-1) ?? null;
    return {
      id: job.id,
      status: job.status,
      version: job.version,
      assignedTo: job.assignedTo ? { ...job.assignedTo } : null,
      lastChange: last
        ? { changedBy: last.changedBy, changedAt: last.changedAt, note: last.note }
        : null,
    };
  }

  private siteWithCustomer(siteId: number): SiteWithCustomerDto {
    const site = this.store.sites.find((s) => s.id === siteId);
    if (!site) throw new Error(`site ${siteId} missing`);
    const customer = this.store.customers.find((c) => c.id === site.customerId);
    if (!customer) throw new Error(`customer ${site.customerId} missing`);
    return {
      ...site,
      customer: {
        id: customer.id,
        name: customer.name,
        contactName: customer.contactName,
        phone: customer.phone,
        email: customer.email,
      },
    };
  }

  private appendHistory(
    jobId: number,
    oldStatus: JobStatus | null,
    newStatus: JobStatus,
    changedBy: string,
    note: string | null,
  ): void {
    const entry: JobHistoryEntry = {
      oldStatus,
      newStatus,
      changedBy,
      changedAt: new Date().toISOString(),
      note,
    };
    const history = this.store.history.get(jobId);
    if (history) history.push(entry);
    else this.store.history.set(jobId, [entry]);
  }

  private clone(job: JobDto): JobDto {
    return {
      ...job,
      site: { ...job.site, customer: { ...job.site.customer } },
      assignedTo: job.assignedTo ? { ...job.assignedTo } : null,
    };
  }
}

function comparePriority(a: Priority, b: Priority): number {
  const rank: Record<Priority, number> = { High: 0, Medium: 1, Low: 2 };
  return rank[a] - rank[b];
}
