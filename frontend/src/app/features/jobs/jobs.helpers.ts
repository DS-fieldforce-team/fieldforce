import { JobStatus } from '../../core/api/models';

/** Date-range preset keys used in the URL (`?range=next7`). */
export const RANGE_PRESETS = [
  'today',
  'tomorrow',
  'thisWeek',
  'next7',
  'last7',
  'thisMonth',
  'all',
] as const;
export type RangePreset = (typeof RANGE_PRESETS)[number];
export const DEFAULT_RANGE: RangePreset = 'next7';

export const RANGE_LABELS: Record<RangePreset, string> = {
  today: 'Today',
  tomorrow: 'Tomorrow',
  thisWeek: 'This week',
  next7: 'Next 7 days',
  last7: 'Last 7 days',
  thisMonth: 'This month',
  all: 'All dates',
};

export interface DateRange {
  /** ISO date `YYYY-MM-DD`, inclusive. `null` means no bound. */
  from: string | null;
  to: string | null;
}

function isoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function addDays(d: Date, n: number): Date {
  const out = new Date(d);
  out.setDate(out.getDate() + n);
  return out;
}

/** Translate a preset into a from/to pair. `today` is the caller's local date. */
export function rangeFromPreset(preset: RangePreset, today: Date = new Date()): DateRange {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  switch (preset) {
    case 'today':
      return { from: isoDate(start), to: isoDate(start) };
    case 'tomorrow': {
      const t = addDays(start, 1);
      return { from: isoDate(t), to: isoDate(t) };
    }
    case 'thisWeek': {
      // Monday-anchored week. getDay(): 0=Sun..6=Sat.
      const day = start.getDay();
      const offset = day === 0 ? -6 : 1 - day;
      const monday = addDays(start, offset);
      return { from: isoDate(monday), to: isoDate(addDays(monday, 6)) };
    }
    case 'next7':
      return { from: isoDate(start), to: isoDate(addDays(start, 6)) };
    case 'last7':
      return { from: isoDate(addDays(start, -6)), to: isoDate(start) };
    case 'thisMonth': {
      const first = new Date(start.getFullYear(), start.getMonth(), 1);
      const last = new Date(start.getFullYear(), start.getMonth() + 1, 0);
      return { from: isoDate(first), to: isoDate(last) };
    }
    case 'all':
      return { from: null, to: null };
  }
}

/** Human label for the subtitle, e.g. "15 Dec – 21 Dec". */
export function formatRangeLabel(range: DateRange): string {
  if (!range.from && !range.to) return 'all dates';
  const from = range.from ? dayMonth(new Date(`${range.from}T00:00`)) : '…';
  const to = range.to ? dayMonth(new Date(`${range.to}T00:00`)) : '…';
  return from === to ? from : `${from} – ${to}`;
}

/** "Mon 15 · 09:00–10:00" for a job's scheduled window. */
export function formatWhen(jobDate: string, start: string, end: string): string {
  const d = new Date(`${jobDate}T00:00`);
  return `${WEEKDAYS[d.getDay()]} ${d.getDate()} · ${start.slice(0, 5)}–${end.slice(0, 5)}`;
}

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as const;
const MONTHS = [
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
] as const;

function dayMonth(d: Date): string {
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

/**
 * The filter state the page holds: all the URL-synced fields in one bag.
 * Every field has a sensible "no filter" value so the URL can stay short.
 */
export interface JobsFilters {
  q: string;
  range: RangePreset;
  status: JobStatus | '';
  assignedTo: number | null;
  /** The explicit "Unassigned" filter; mutually exclusive with `assignedTo`. */
  unassigned: boolean;
  /** Only open jobs whose window has passed (the dashboard's Overdue rule). */
  overdue: boolean;
  /** An explicit date range from a link (the dashboard); it replaces the `range` preset. */
  from: string | null;
  to: string | null;
  page: number;
}

export const EMPTY_FILTERS: JobsFilters = {
  q: '',
  range: DEFAULT_RANGE,
  status: '',
  assignedTo: null,
  unassigned: false,
  overdue: false,
  from: null,
  to: null,
  page: 1,
};

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function isoDateOrNull(value: string | null | undefined): string | null {
  return value && ISO_DATE.test(value) ? value : null;
}

/** The dates to query: an explicit `from`/`to` from a link wins over the preset. */
export function effectiveRange(filters: JobsFilters, today: Date = new Date()): DateRange {
  if (filters.from || filters.to) return { from: filters.from, to: filters.to };
  return rangeFromPreset(filters.range, today);
}

/** Read URL query params into the filter state. Unknown values fall back to defaults. */
export function filtersFromParams(params: Record<string, string | null>): JobsFilters {
  const rangeIn = params['range'];
  const range = (RANGE_PRESETS as readonly string[]).includes(rangeIn ?? '')
    ? (rangeIn as RangePreset)
    : DEFAULT_RANGE;
  const statusIn = params['status'];
  const statuses: string[] = Object.values(JobStatus);
  const status = statusIn && statuses.includes(statusIn) ? (statusIn as JobStatus) : '';
  const unassigned = params['assignedTo'] === 'unassigned' || params['unassigned'] === 'true';
  const assignedToNum = unassigned
    ? null
    : params['assignedTo']
      ? Number(params['assignedTo'])
      : null;
  const pageNum = params['page'] ? Math.max(1, Math.floor(Number(params['page']))) : 1;
  return {
    q: params['q'] ?? '',
    range,
    status,
    assignedTo: Number.isFinite(assignedToNum) ? assignedToNum : null,
    unassigned,
    overdue: params['overdue'] === 'true',
    from: isoDateOrNull(params['from']),
    to: isoDateOrNull(params['to']),
    page: Number.isFinite(pageNum) ? pageNum : 1,
  };
}

/** Write filter state back as a sparse query-params object (defaults are omitted). */
export function paramsFromFilters(filters: JobsFilters): Record<string, string | null> {
  const out: Record<string, string | null> = {
    q: filters.q ? filters.q : null,
    range: filters.range === DEFAULT_RANGE ? null : filters.range,
    status: filters.status ? filters.status : null,
    assignedTo: filters.unassigned
      ? 'unassigned'
      : filters.assignedTo !== null
        ? String(filters.assignedTo)
        : null,
    overdue: filters.overdue ? 'true' : null,
    from: filters.from,
    to: filters.to,
    page: filters.page > 1 ? String(filters.page) : null,
  };
  return out;
}
