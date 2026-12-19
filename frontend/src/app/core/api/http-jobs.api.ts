import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AssignInput,
  FailInput,
  JobsApi,
  JobsQuery,
  ScheduleQuery,
  StatusActionInput,
  UnassignInput,
} from './jobs.api';
import {
  JobCreate,
  JobDto,
  JobHistoryEntry,
  JobStatusResult,
  JobUpdate,
  ScheduleDto,
} from './models';
import { PagedResult } from './paged';
import { toQueryParams } from './query-params';

/** The real /api/jobs calls (docs/api-contract.md §Jobs). */
@Injectable()
export class HttpJobsApi extends JobsApi {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiBaseUrl}/jobs`;

  list(query: JobsQuery): Observable<PagedResult<JobDto>> {
    return this.http.get<PagedResult<JobDto>>(this.url, { params: toQueryParams(query) });
  }

  getSchedule(query: ScheduleQuery): Observable<ScheduleDto> {
    return this.http.get<ScheduleDto>(`${this.url}/schedule`, { params: toQueryParams(query) });
  }

  getMine(date: string): Observable<JobDto[]> {
    return this.http.get<JobDto[]>(`${this.url}/mine`, { params: toQueryParams({ date }) });
  }

  getById(id: number): Observable<JobDto> {
    return this.http.get<JobDto>(`${this.url}/${id}`);
  }

  create(input: JobCreate): Observable<JobDto> {
    return this.http.post<JobDto>(this.url, input);
  }

  /** 409 CONCURRENT_MODIFICATION when `version` is stale. */
  update(id: number, input: JobUpdate): Observable<JobDto> {
    return this.http.put<JobDto>(`${this.url}/${id}`, input);
  }

  remove(id: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }

  getHistory(id: number): Observable<JobHistoryEntry[]> {
    return this.http.get<JobHistoryEntry[]>(`${this.url}/${id}/history`);
  }

  assign(id: number, input: AssignInput): Observable<JobStatusResult> {
    return this.action(id, 'assign', input);
  }

  unassign(id: number, input: UnassignInput): Observable<JobStatusResult> {
    return this.action(id, 'unassign', input);
  }

  start(id: number, input: StatusActionInput): Observable<JobStatusResult> {
    return this.action(id, 'start', input);
  }

  complete(id: number, input: StatusActionInput): Observable<JobStatusResult> {
    return this.action(id, 'complete', input);
  }

  fail(id: number, input: FailInput): Observable<JobStatusResult> {
    return this.action(id, 'fail', input);
  }

  private action(id: number, verb: string, body: object): Observable<JobStatusResult> {
    return this.http.post<JobStatusResult>(`${this.url}/${id}/${verb}`, body);
  }
}
