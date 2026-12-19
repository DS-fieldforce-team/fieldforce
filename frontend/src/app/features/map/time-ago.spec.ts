import { timeAgo } from './time-ago';

const now = new Date('2026-12-15T10:00:00Z');

describe('timeAgo', () => {
  it.each([
    ['2026-12-15T09:59:30Z', 'just now'],
    ['2026-12-15T09:58:00Z', '2 min ago'],
    ['2026-12-15T09:01:00Z', '59 min ago'],
    ['2026-12-15T07:00:00Z', '3 h ago'],
    ['2026-12-13T09:00:00Z', '2 d ago'],
  ])('shows %s as "%s"', (iso, expected) => {
    expect(timeAgo(iso, now)).toBe(expected);
  });
});
