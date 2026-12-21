import {
  formatDayShort,
  formatWeekLabel,
  groupByDay,
  isWeekend,
  shiftByView,
  weekRange,
} from './week.helpers';

describe('week helpers', () => {
  describe('weekRange', () => {
    it('anchors Monday for a Wednesday input', () => {
      const r = weekRange('2026-12-16'); // Wed
      expect(r.from).toBe('2026-12-14');
      expect(r.to).toBe('2026-12-20');
      expect(r.days).toHaveLength(7);
      expect(r.days[0]).toBe('2026-12-14');
      expect(r.days[6]).toBe('2026-12-20');
    });

    it('treats Sunday as the end of its week, not the start', () => {
      const r = weekRange('2026-12-20'); // Sun
      expect(r.from).toBe('2026-12-14');
      expect(r.to).toBe('2026-12-20');
    });

    it('crosses a month boundary', () => {
      const r = weekRange('2026-12-29'); // Tue
      expect(r.from).toBe('2026-12-28');
      expect(r.to).toBe('2027-01-03');
    });
  });

  describe('formatWeekLabel', () => {
    it('renders the single-month shape from the wireframe', () => {
      expect(formatWeekLabel('2026-12-15', '2026-12-21')).toBe('15 – 21 Dec 2026');
    });
    it('renders cross-month, same-year weeks', () => {
      expect(formatWeekLabel('2026-11-30', '2026-12-06')).toBe('30 Nov – 6 Dec 2026');
    });
    it('renders cross-year weeks', () => {
      expect(formatWeekLabel('2026-12-28', '2027-01-03')).toBe('28 Dec 2026 – 3 Jan 2027');
    });
  });

  describe('formatDayShort', () => {
    it('matches the Mon 15 column header shape', () => {
      expect(formatDayShort('2026-12-14')).toBe('Mon 14');
    });
  });

  describe('isWeekend', () => {
    it('is true only for Saturday and Sunday', () => {
      expect(isWeekend('2026-12-19')).toBe(true); // Sat
      expect(isWeekend('2026-12-20')).toBe(true); // Sun
      expect(isWeekend('2026-12-15')).toBe(false); // Mon
    });
  });

  describe('groupByDay', () => {
    it('buckets jobs by jobDate and keeps empty days', () => {
      const days = ['2026-12-14', '2026-12-15', '2026-12-16'];
      const jobs = [
        { jobDate: '2026-12-15', id: 1 },
        { jobDate: '2026-12-16', id: 2 },
        { jobDate: '2026-12-16', id: 3 },
        { jobDate: '2026-12-01', id: 99 }, // out of range, dropped
      ];
      const grouped = groupByDay(jobs, days);
      expect(grouped['2026-12-14']).toHaveLength(0);
      expect(grouped['2026-12-15']).toHaveLength(1);
      expect(grouped['2026-12-16']).toHaveLength(2);
    });
  });

  describe('shiftByView', () => {
    it('shifts by one day in day view and seven days in week view', () => {
      expect(shiftByView('2026-12-15', 'day', 1)).toBe('2026-12-16');
      expect(shiftByView('2026-12-15', 'day', -1)).toBe('2026-12-14');
      expect(shiftByView('2026-12-15', 'week', 1)).toBe('2026-12-22');
      expect(shiftByView('2026-12-15', 'week', -1)).toBe('2026-12-08');
    });
  });
});
