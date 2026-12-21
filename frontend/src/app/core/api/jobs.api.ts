import { Observable } from 'rxjs';
import { PageRequest, PagedResult } from './paged';
import {
  JobCreate,
  JobDto,
  JobHistoryEntry,
  JobStatus,
  JobStatusResult,
  JobUpdate,
  ScheduleDto,
} from './models';

export interface JobsQuery extends PageRequest {
  from?: string;
  to?: string;
  status?: JobStatus;
  assignedTo?: number;
  unassigned?: boolean;
  overdue?: boolean;
}

export interface ScheduleQuery {
  from: string;
  to: string;
}

export interface AssignInput {
  staffId: number;
  version: number;
}

export interface UnassignInput {
  version: number;
}

export interface StatusActionInput {
  clientRequestId?: string;
}

export interface FailInput extends StatusActionInput {
  reason: string;
}

/** /api/jobs — docs/api-contract.md §Jobs. */
export abstract class JobsApi {
  abstract list(query: JobsQuery): Observable<PagedResult<JobDto>>;
  abstract getSchedule(query: ScheduleQuery): Observable<ScheduleDto>;
  abstract getMine(date: string): Observable<JobDto[]>;
  abstract getById(id: number): Observable<JobDto>;
  abstract create(input: JobCreate): Observable<JobDto>;
  abstract update(id: number, input: JobUpdate): Observable<JobDto>;
  abstract remove(id: number): Observable<void>;
  abstract getHistory(id: number): Observable<JobHistoryEntry[]>;

  abstract assign(id: number, input: AssignInput): Observable<JobStatusResult>;
  abstract unassign(id: number, input: UnassignInput): Observable<JobStatusResult>;
  abstract start(id: number, input: StatusActionInput): Observable<JobStatusResult>;
  abstract complete(id: number, input: StatusActionInput): Observable<JobStatusResult>;
  abstract fail(id: number, input: FailInput): Observable<JobStatusResult>;
}
