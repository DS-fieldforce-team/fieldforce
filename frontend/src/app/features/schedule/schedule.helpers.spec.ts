import { JobDto, JobStatus, Priority } from '../../core/api/models';
import {
  formatDayLabel,
  parseView,
  pillLabel,
  pillPosition,
  shiftDate,
  todayIso,
} from './schedule.helpers';

const JOB: JobDto = {
  id: 1,
  title: 'Boiler service',
  description: '',
  site: {
    id: 1,
    customerId: 1,
    name: 'A',
    address: '',
    latitude: 0,
    longitude: 0,
    customer: { id: 1, name: 'C', contactName: '', phone: '', email: '' },
  },
  jobDate: '2026-12-15',
  windowStart: '09:00:00',
  windowEnd: '10:00:00',
  priority: Priority.Medium,
  assignedTo: null,
  status: JobStatus.Assigned,
  failureReason: null,
  isOverdue: false,
  version: 1,
};

describe('schedule helpers', () => {
  describe('shiftDate', () => {
    it('adds and subtracts days across month boundaries', () => {
      expect(shiftDate('2026-12-15', 1)).toBe('2026-12-16');
      expect(shiftDate('2026-12-01', -1)).toBe('2026-11-30');
    });
    it('returns the input back on an invalid date', () => {
      expect(shiftDate('not-a-date', 3)).toBe('not-a-date');
    });
  });

  describe('todayIso', () => {
    it('formats local-time Y-M-D with padding', () => {
      expect(todayIso(new Date(2026, 0, 2))).toBe('2026-01-02');
    });
  });

  describe('formatDayLabel', () => {
    it('renders the wireframe shape', () => {
      expect(formatDayLabel('2026-12-14')).toBe('Mon 14 Dec 2026');
    });
  });

  describe('pillPosition', () => {
    it('centres a 09:00–10:00 pill on the 07–18 axis', () => {
      const { leftPct, widthPct } = pillPosition('09:00:00', '10:00:00');
      expect(Math.round(leftPct)).toBe(18); // (9-7)/11 ≈ 18.18
      expect(Math.round(widthPct)).toBe(9); // 1/11 ≈ 9.09
    });
    it('clamps a job that extends past the window', () => {
      const { leftPct, widthPct } = pillPosition('06:00:00', '20:00:00');
      expect(leftPct).toBe(0);
      expect(Math.round(widthPct)).toBe(100);
    });
    it('returns a zero-width pill for invalid times', () => {
      expect(pillPosition('', '')).toEqual({ leftPct: 0, widthPct: 0 });
    });
  });

  describe('pillLabel', () => {
    it('prefixes a status glyph when the job is running/terminal', () => {
      expect(pillLabel({ ...JOB, status: JobStatus.Started })).toBe('▶ Boiler service');
      expect(pillLabel({ ...JOB, status: JobStatus.Completed })).toBe('✓ Boiler service');
      expect(pillLabel({ ...JOB, status: JobStatus.Failed })).toBe('✕ Boiler service');
    });
    it('omits the glyph on Assigned', () => {
      expect(pillLabel(JOB)).toBe('Boiler service');
    });
  });

  describe('parseView', () => {
    it('narrows the raw param', () => {
      expect(parseView('week')).toBe('week');
      expect(parseView('day')).toBe('day');
      expect(parseView(null)).toBe('day');
      expect(parseView('bogus')).toBe('day');
    });
  });
});
