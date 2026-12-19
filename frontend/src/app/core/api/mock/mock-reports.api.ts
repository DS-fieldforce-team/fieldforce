import { Injectable, inject } from '@angular/core';
import { Observable, of } from 'rxjs';
import { ReportDto } from '../models';
import { ReportSubmission, ReportsApi } from '../reports.api';
import { problem } from './mock-errors';
import { MockStore } from './mock-store';

@Injectable()
export class MockReportsApi extends ReportsApi {
  private readonly store = inject(MockStore);

  submit(jobId: number, submission: ReportSubmission): Observable<ReportDto> {
    if (!this.store.jobs.some((j) => j.id === jobId)) {
      return problem(404, 'NOT_FOUND', `Job ${jobId} not found`);
    }
    if (submission.photos.length < 1 || submission.photos.length > 5) {
      return problem(400, 'VALIDATION_FAILED', 'Between 1 and 5 photos required.');
    }
    // An idempotent replay returns the existing report instead of a duplicate.
    const existing = this.store.reports.get(jobId);
    if (existing) return of({ ...existing, photos: existing.photos.map((p) => ({ ...p })) });

    const photos = submission.photos.map((_, index) => {
      const id = this.store.newPhotoId();
      void index;
      return { id, url: `/api/files/${id}` };
    });
    const signatureId = this.store.newPhotoId();
    const report: ReportDto = {
      notes: submission.notes,
      photos,
      signatureUrl: `/api/files/${signatureId}`,
      submittedAt: new Date().toISOString(),
    };
    this.store.reports.set(jobId, report);
    return of({ ...report, photos: report.photos.map((p) => ({ ...p })) });
  }

  getForJob(jobId: number): Observable<ReportDto> {
    const report = this.store.reports.get(jobId);
    if (!report) return problem(404, 'NOT_FOUND', `Report for job ${jobId} not found`);
    return of({ ...report, photos: report.photos.map((p) => ({ ...p })) });
  }
}
