import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { JobStatus } from '../models';
import { DashboardApi } from '../dashboard.api';
import { provideApis } from '../api.providers';

describe('MockDashboardApi', () => {
  let api: DashboardApi;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideApis()] });
    api = TestBed.inject(DashboardApi);
  });

  it('summary counts match the seeded jobs for the day', async () => {
    const summary = await firstValueFrom(api.summary('2026-12-19'));
    expect(summary.inProgress).toBeGreaterThan(0);
    expect(summary.unassigned).toBeGreaterThanOrEqual(1);
    expect(summary.completedToday).toBe(0);
  });

  it('attention returns overdue and unassigned buckets', async () => {
    const attention = await firstValueFrom(api.attention('2026-12-19'));
    expect(Array.isArray(attention.overdue)).toBe(true);
    expect(Array.isArray(attention.unassigned)).toBe(true);
    expect(attention.unassigned.every((j) => j.assignedTo === null)).toBe(true);
    expect(
      attention.overdue.every(
        (j) => j.status !== JobStatus.Completed && j.status !== JobStatus.Failed,
      ),
    ).toBe(true);
  });

  it('summary and attention share the same day filter', async () => {
    const day = '2026-12-19';
    const [summary, attention] = await Promise.all([
      firstValueFrom(api.summary(day)),
      firstValueFrom(api.attention(day)),
    ]);
    expect(summary.unassigned).toBe(attention.unassigned.length);
  });
});
