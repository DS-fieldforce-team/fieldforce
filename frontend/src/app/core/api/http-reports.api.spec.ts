import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HttpReportsApi } from './http-reports.api';
import { ReportDto } from './models';

const report: ReportDto = {
  notes: 'Replaced the filter.',
  photos: [{ id: 1, url: '/api/files/abc' }],
  signatureUrl: '/api/files/sig',
  submittedAt: '2026-12-22T03:00:00Z',
};

describe('HttpReportsApi', () => {
  let api: HttpReportsApi;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), HttpReportsApi],
    });
    api = TestBed.inject(HttpReportsApi);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('reads a job report from the relative /api URL', () => {
    let received: ReportDto | undefined;
    api.getForJob(32).subscribe((r) => (received = r));
    const req = backend.expectOne('/api/jobs/32/report');
    expect(req.request.method).toBe('GET');
    req.flush(report);
    expect(received).toEqual(report);
  });

  it('submits notes, photos, signature and the retry key as a form', () => {
    api
      .submit(32, {
        notes: 'Done',
        photos: [new Blob(['a'], { type: 'image/jpeg' })],
        signature: new Blob(['s'], { type: 'image/png' }),
        clientRequestId: '11111111-1111-4111-8111-111111111111',
      })
      .subscribe();
    const req = backend.expectOne('/api/jobs/32/report');
    expect(req.request.method).toBe('POST');
    const form = req.request.body as FormData;
    expect(form.get('notes')).toBe('Done');
    expect(form.getAll('photos[]')).toHaveLength(1);
    expect(form.get('signature')).toBeInstanceOf(Blob);
    expect(form.get('clientRequestId')).toBe('11111111-1111-4111-8111-111111111111');
    req.flush(report);
  });
});
