import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FieldApi } from './field-api';
import { photoSize } from './job-report';

describe('Field report', () => {
  it('fits wide and tall photos without upscaling', () => {
    expect(photoSize(3200, 1600)).toEqual([1600, 800]);
    expect(photoSize(1200, 2400)).toEqual([800, 1600]);
    expect(photoSize(320, 100)).toEqual([320, 100]);
  });
  it.each([true, false])('completes only after an accepted report (%s)', (accepted) => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const http = TestBed.inject(HttpTestingController);
    const data = {
      jobId: 4,
      signature: new Blob(),
      photos: [new Blob()],
      notes: 'Done',
      clientRequestId: 'report',
      completionId: 'complete',
    };
    let rejected = false;
    TestBed.inject(FieldApi)
      .finish(data)
      .subscribe({
        error: () => {
          rejected = true;
        },
      });
    const post = http.expectOne('/api/jobs/4/report');
    const form: FormData = post.request.body;
    expect(form.get('clientRequestId')).toBe('report');
    expect(form.getAll('photos[]')).toHaveLength(1);
    if (accepted) {
      post.flush({});
      const complete = http.expectOne('/api/jobs/4/complete');
      expect(complete.request.body.clientRequestId).toBe('complete');
      complete.flush({});
    } else post.flush({}, { status: 400, statusText: 'Invalid' });
    expect(rejected).toBe(!accepted);
    http.verify();
  });
});
