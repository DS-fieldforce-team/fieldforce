import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { ReportDto } from './models';
import { ReportSubmission, ReportsApi } from './reports.api';

/** The real /api/jobs/{id}/report calls (docs/api-contract.md §Reports). */
@Injectable()
export class HttpReportsApi extends ReportsApi {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiBaseUrl}/jobs`;

  submit(jobId: number, submission: ReportSubmission): Observable<ReportDto> {
    const form = new FormData();
    form.append('notes', submission.notes);
    submission.photos.forEach((photo, index) =>
      form.append('photos[]', photo, `photo-${index}.jpg`),
    );
    form.append('signature', submission.signature, 'signature.png');
    form.append('clientRequestId', submission.clientRequestId);
    return this.http.post<ReportDto>(`${this.url}/${jobId}/report`, form);
  }

  getForJob(jobId: number): Observable<ReportDto> {
    return this.http.get<ReportDto>(`${this.url}/${jobId}/report`);
  }
}
