import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { concatMap, Observable } from 'rxjs';
import { DutyStatusDto, JobDto, JobStatusResult, ReportDto } from '../../core/api/models';
import { ReportSubmission } from '../../core/api/reports.api';

export interface Completion extends ReportSubmission {
  jobId: number;
  completionId: string;
}

/** Field endpoints share real job IDs without changing the planner providers. */
@Injectable({ providedIn: 'root' })
export class FieldApi {
  private readonly http = inject(HttpClient);

  /** Today's jobs in server order. */
  getMine(date: string): Observable<JobDto[]> {
    return this.http.get<JobDto[]>('/api/jobs/mine', { params: { date } });
  }
  /** Current duty status. */
  me(): Observable<DutyStatusDto> {
    return this.http.get<DutyStatusDto>('/api/duty/me');
  }
  /** Change duty status. */
  duty(ending: boolean): Observable<DutyStatusDto> {
    return this.http.post<DutyStatusDto>(ending ? '/api/duty/end' : '/api/duty/start', {});
  }
  /** Request a job transition. */
  action(
    id: number,
    verb: 'start' | 'fail' | 'complete',
    key: string,
    reason?: string,
  ): Observable<JobStatusResult> {
    return this.http.post<JobStatusResult>('/api/jobs/' + id + '/' + verb, {
      clientRequestId: key,
      reason,
    });
  }
  /** Store the report before completing. Each step has its own stable retry key. */
  finish(data: Completion): Observable<JobStatusResult> {
    const form = new FormData();
    form.append('notes', data.notes);
    form.append('clientRequestId', data.clientRequestId);
    form.append('signature', data.signature, 'signature.png');
    for (const photo of data.photos) form.append('photos[]', photo, 'photo.jpg');
    return this.http
      .post<ReportDto>('/api/jobs/' + data.jobId + '/report', form)
      .pipe(concatMap(() => this.action(data.jobId, 'complete', data.completionId)));
  }
}
