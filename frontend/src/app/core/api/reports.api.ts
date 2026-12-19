import { Observable } from 'rxjs';
import { ReportDto } from './models';

export interface ReportSubmission {
  notes: string;
  photos: Blob[];
  signature: Blob;
  clientRequestId: string;
}

/** /api/jobs/{id}/report — docs/api-contract.md §Reports. */
export abstract class ReportsApi {
  abstract submit(jobId: number, submission: ReportSubmission): Observable<ReportDto>;
  abstract getForJob(jobId: number): Observable<ReportDto>;
}
