import { JobHistoryEntry, JobStatus } from '../../../core/api/models';
import {
  formatLongDate,
  hhmmOnly,
  lockedMessage,
  newestFirst,
  tookFromHistory,
} from './job-detail.helpers';

const base: Omit<JobHistoryEntry, 'newStatus' | 'changedAt'> = {
  oldStatus: null,
  changedBy: 'Bilal',
  note: null,
};

describe('job-detail helpers', () => {
  describe('newestFirst', () => {
    it('reverses the server order without mutating the input', () => {
      const entries: JobHistoryEntry[] = [
        { ...base, newStatus: JobStatus.Created, changedAt: '2026-12-10T09:00:00Z' },
        { ...base, newStatus: JobStatus.Assigned, changedAt: '2026-12-10T10:00:00Z' },
      ];
      const copy = [...entries];
      expect(newestFirst(entries).map((e) => e.newStatus)).toEqual(['Assigned', 'Created']);
      expect(entries).toEqual(copy);
    });
  });

  describe('tookFromHistory', () => {
    it('returns null until both Started and an ending entry exist', () => {
      expect(
        tookFromHistory([
          { ...base, newStatus: JobStatus.Started, changedAt: '2026-12-15T09:10:00' },
        ]),
      ).toBeNull();
    });

    it('computes minutes between Started and Completed', () => {
      const took = tookFromHistory([
        { ...base, newStatus: JobStatus.Started, changedAt: '2026-12-15T09:10:00' },
        { ...base, newStatus: JobStatus.Completed, changedAt: '2026-12-15T10:02:00' },
      ]);
      expect(took?.minutes).toBe(52);
      expect(took?.startLabel).toBe('09:10');
      expect(took?.endLabel).toBe('10:02');
    });

    it('also measures through a Failed ending', () => {
      const took = tookFromHistory([
        { ...base, newStatus: JobStatus.Started, changedAt: '2026-12-15T09:00:00' },
        { ...base, newStatus: JobStatus.Failed, changedAt: '2026-12-15T09:30:00' },
      ]);
      expect(took?.minutes).toBe(30);
    });
  });

  describe('formatLongDate', () => {
    it('renders the weekday and month in the wireframe shape', () => {
      expect(formatLongDate('2026-12-14')).toBe('Mon 14 Dec 2026');
    });
    it('returns the input back on an invalid date', () => {
      expect(formatLongDate('not-a-date')).toBe('not-a-date');
    });
  });

  describe('hhmmOnly', () => {
    it('strips the seconds suffix', () => {
      expect(hhmmOnly('09:00:00')).toBe('09:00');
    });
  });

  describe('lockedMessage', () => {
    it('is null for editable statuses', () => {
      expect(lockedMessage(JobStatus.Created)).toBeNull();
      expect(lockedMessage(JobStatus.Assigned)).toBeNull();
    });
    it('explains why terminal and running states are locked', () => {
      expect(lockedMessage(JobStatus.Started)).toContain("can't be edited");
      expect(lockedMessage(JobStatus.Completed)).toContain('Completed');
      expect(lockedMessage(JobStatus.Failed)).toContain('Failed');
    });
  });
});
