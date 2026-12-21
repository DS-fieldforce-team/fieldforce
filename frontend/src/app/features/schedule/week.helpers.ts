import { formatIso, shiftDate } from './schedule.helpers';

export interface WeekRange {
  from: string;
  to: string;
  /** Mon → Sun ISO dates, seven entries. */
  days: string[];
}

/** Monday→Sunday week that contains the given date (local time). */
export function weekRange(iso: string): WeekRange {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) {
    return { from: iso, to: iso, days: [iso] };
  }
  // JS getDay(): 0=Sun..6=Sat. Shift to Monday-first.
  const dow = d.getDay();
  const mondayOffset = dow === 0 ? -6 : 1 - dow;
  const monday = new Date(d);
  monday.setDate(d.getDate() + mondayOffset);
  const days = Array.from({ length: 7 }, (_, i) => {
    const day = new Date(monday);
    day.setDate(monday.getDate() + i);
    return formatIso(day);
  });
  return { from: days[0], to: days[6], days };
}

const MONTHS_SHORT = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/** "15 – 21 Dec 2026" or "28 Dec 2026 – 3 Jan 2027" across months. */
export function formatWeekLabel(fromIso: string, toIso: string): string {
  const a = new Date(`${fromIso}T00:00:00`);
  const b = new Date(`${toIso}T00:00:00`);
  if (Number.isNaN(a.getTime()) || Number.isNaN(b.getTime())) return `${fromIso} – ${toIso}`;
  const sameMonth = a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth();
  if (sameMonth) {
    return `${a.getDate()} – ${b.getDate()} ${MONTHS_SHORT[b.getMonth()]} ${b.getFullYear()}`;
  }
  const sameYear = a.getFullYear() === b.getFullYear();
  const left = sameYear
    ? `${a.getDate()} ${MONTHS_SHORT[a.getMonth()]}`
    : `${a.getDate()} ${MONTHS_SHORT[a.getMonth()]} ${a.getFullYear()}`;
  const right = `${b.getDate()} ${MONTHS_SHORT[b.getMonth()]} ${b.getFullYear()}`;
  return `${left} – ${right}`;
}

const WEEKDAYS_SHORT = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

/** "Mon 15" for the column headers. */
export function formatDayShort(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  return `${WEEKDAYS_SHORT[d.getDay()]} ${d.getDate()}`;
}

export function isWeekend(iso: string): boolean {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return false;
  const dow = d.getDay();
  return dow === 0 || dow === 6;
}

/** Group a staff member's or the unassigned list's jobs into day → list. */
export function groupByDay<T extends { jobDate: string }>(
  jobs: T[],
  dayIsos: string[],
): Record<string, T[]> {
  const out: Record<string, T[]> = {};
  for (const iso of dayIsos) out[iso] = [];
  for (const job of jobs) {
    if (out[job.jobDate]) out[job.jobDate].push(job);
  }
  return out;
}

/** Shift by one day in day view, by one week in week view. */
export function shiftByView(iso: string, view: 'day' | 'week', direction: 1 | -1): string {
  return shiftDate(iso, direction * (view === 'week' ? 7 : 1));
}
