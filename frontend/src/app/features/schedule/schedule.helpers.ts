import { JobDto } from '../../core/api/models';

/** Fixed office window — matches the wireframe's 07:00–18:00 header. */
export const DAY_START_HOUR = 7;
export const DAY_END_HOUR = 18;
export const HOUR_SLOTS = Array.from(
  { length: DAY_END_HOUR - DAY_START_HOUR + 1 },
  (_, i) => DAY_START_HOUR + i,
);

/** Today in local time, formatted as YYYY-MM-DD. */
export function todayIso(now: Date = new Date()): string {
  return formatIso(now);
}

export function formatIso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

/** Date arithmetic without touching the Date timezone — safe for YYYY-MM-DD. */
export function shiftDate(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  d.setDate(d.getDate() + days);
  return formatIso(d);
}

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function formatDayLabel(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  return `${WEEKDAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

export interface PillPosition {
  leftPct: number;
  widthPct: number;
}

/**
 * Place a pill on the hours axis. Returns 0–100 percentages clamped to the
 * visible window so a job that starts before 07:00 still renders at the left
 * edge and one that ends after 18:00 still fits.
 */
export function pillPosition(
  windowStart: string,
  windowEnd: string,
  firstHour: number = DAY_START_HOUR,
  lastHour: number = DAY_END_HOUR,
): PillPosition {
  const span = lastHour - firstHour;
  const startH = hoursFrom(windowStart);
  const endH = hoursFrom(windowEnd);
  if (startH === null || endH === null || span <= 0) return { leftPct: 0, widthPct: 0 };
  const start = Math.max(firstHour, Math.min(startH, lastHour));
  const end = Math.max(firstHour, Math.min(endH, lastHour));
  const leftPct = ((start - firstHour) / span) * 100;
  const widthPct = Math.max(2, ((end - start) / span) * 100);
  return { leftPct, widthPct };
}

function hoursFrom(hhmmss: string): number | null {
  if (!hhmmss || hhmmss.length < 5) return null;
  const h = Number(hhmmss.slice(0, 2));
  const m = Number(hhmmss.slice(3, 5));
  if (Number.isNaN(h) || Number.isNaN(m)) return null;
  return h + m / 60;
}

/** Short status prefix used inside pills, e.g. "▶ Started · Boiler service". */
export function pillLabel(job: JobDto): string {
  const prefix = statusPrefix(job);
  return prefix ? `${prefix} ${job.title}` : job.title;
}

function statusPrefix(job: JobDto): string {
  switch (job.status) {
    case 'Started':
      return '▶';
    case 'Completed':
      return '✓';
    case 'Failed':
      return '✕';
    default:
      return '';
  }
}

export type ScheduleView = 'day' | 'week';

export function parseView(raw: string | null | undefined): ScheduleView {
  return raw === 'week' ? 'week' : 'day';
}
