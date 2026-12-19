import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { JobStatus, Priority } from '../models';
import { JobsApi } from '../jobs.api';
import { MockJobsApi } from './mock-jobs.api';

describe('MockJobsApi', () => {
  let api: JobsApi;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [{ provide: JobsApi, useClass: MockJobsApi }] });
    api = TestBed.inject(JobsApi);
  });

  it('list filters by status', async () => {
    const page = await firstValueFrom(api.list({ status: JobStatus.Completed }));
    expect(page.items.length).toBeGreaterThan(0);
    expect(page.items.every((j) => j.status === JobStatus.Completed)).toBe(true);
  });

  it('list rejects both assignedTo and unassigned together', async () => {
    await expect(
      firstValueFrom(api.list({ assignedTo: 3, unassigned: true })),
    ).rejects.toMatchObject({ status: 400, error: { code: 'VALIDATION_FAILED' } });
  });

  it('getSchedule returns an unassigned bucket and one row per active FieldStaff', async () => {
    const schedule = await firstValueFrom(
      api.getSchedule({ from: '2026-12-19', to: '2026-12-19' }),
    );
    expect(schedule.unassigned.every((j) => j.assignedTo === null)).toBe(true);
    expect(schedule.staff.length).toBeGreaterThan(0);
    for (const row of schedule.staff) {
      expect(row.jobs.every((j) => j.assignedTo?.id === row.user.id)).toBe(true);
    }
  });

  it('create with an assignee starts in Assigned status at version 1', async () => {
    const created = await firstValueFrom(
      api.create({
        title: 'New job',
        description: 'desc',
        siteId: 1,
        jobDate: '2026-12-21',
        windowStart: '09:00',
        windowEnd: '10:00',
        priority: Priority.Medium,
        assignedTo: 3,
      }),
    );
    expect(created.status).toBe(JobStatus.Assigned);
    expect(created.version).toBe(1);
    expect(created.assignedTo?.id).toBe(3);
  });

  it('assign a Created job moves it to Assigned and bumps version', async () => {
    const before = await firstValueFrom(api.getById(3));
    expect(before.status).toBe(JobStatus.Created);
    const result = await firstValueFrom(api.assign(3, { staffId: 3, version: before.version }));
    expect(result.status).toBe(JobStatus.Assigned);
    const after = await firstValueFrom(api.getById(3));
    expect(after.version).toBe(before.version + 1);
    expect(after.assignedTo?.id).toBe(3);
  });

  it('assign with a stale version is a 409 CONCURRENT_MODIFICATION', async () => {
    const job = await firstValueFrom(api.getById(3));
    await firstValueFrom(api.assign(3, { staffId: 3, version: job.version }));
    await expect(
      firstValueFrom(api.assign(3, { staffId: 3, version: job.version })),
    ).rejects.toMatchObject({
      status: 409,
      error: { code: 'CONCURRENT_MODIFICATION' },
    });
  });

  it('complete without a report is a 400 VALIDATION_FAILED', async () => {
    // Job 1 is Started (seed) but has no report yet.
    await expect(firstValueFrom(api.complete(1, {}))).rejects.toMatchObject({
      status: 400,
      error: { code: 'VALIDATION_FAILED' },
    });
  });

  it('fail with a reason shorter than 5 characters is a 400 VALIDATION_FAILED', async () => {
    await expect(firstValueFrom(api.fail(1, { reason: 'bad' }))).rejects.toMatchObject({
      status: 400,
      error: { code: 'VALIDATION_FAILED' },
    });
  });

  it('getMine returns the seeded field user jobs ordered by windowStart', async () => {
    const jobs = await firstValueFrom(api.getMine('2026-12-19'));
    expect(jobs.length).toBeGreaterThan(0);
    const starts = jobs.map((j) => j.windowStart);
    expect([...starts].sort()).toEqual(starts);
  });
});
