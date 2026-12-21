import { JobHistoryEntry, JobStatus } from '../../../core/api/models';

/** Oldest → newest from the API becomes newest → oldest for the right-column timeline. */
export function newestFirst(entries: JobHistoryEntry[]): JobHistoryEntry[] {
  return [...entries].reverse();
}

export interface TookRange {
  startedAt: string;
  endedAt: string;
  startLabel: string;
  endLabel: string;
  minutes: number;
}

/**
 * The "Took" line on the info card — derived from the history, since JobDto
 * doesn't carry started/completed timestamps.
 */
export function tookFromHistory(entries: JobHistoryEntry[]): TookRange | null {
  const started = entries.find((e) => e.newStatus === JobStatus.Started);
  const ended = entries.find(
    (e) => e.newStatus === JobStatus.Completed || e.newStatus === JobStatus.Failed,
  );
  if (!started || !ended) return null;
  const startAt = new Date(started.changedAt);
  const endAt = new Date(ended.changedAt);
  if (Number.isNaN(startAt.getTime()) || Number.isNaN(endAt.getTime())) return null;
  const minutes = Math.max(0, Math.round((endAt.getTime() - startAt.getTime()) / 60000));
  return {
    startedAt: started.changedAt,
    endedAt: ended.changedAt,
    startLabel: hhmm(startAt),
    endLabel: hhmm(endAt),
    minutes,
  };
}

function hhmm(d: Date): string {
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

/** Narrow "Jun 15 2026" / "Mon 15 Dec 2026" style for the Date row. */
const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function formatLongDate(isoDate: string): string {
  const d = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(d.getTime())) return isoDate;
  return `${WEEKDAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

/** "09:00:00" → "09:00". */
export function hhmmOnly(hhmmss: string): string {
  return hhmmss.length >= 5 ? hhmmss.slice(0, 5) : hhmmss;
}

/** The read-only banner message that mirrors the wireframe's top-right hint. */
export function lockedMessage(status: JobStatus): string | null {
  switch (status) {
    case JobStatus.Started:
      return "Started jobs can't be edited";
    case JobStatus.Completed:
      return "Completed jobs can't be edited";
    case JobStatus.Failed:
      return "Failed jobs can't be edited";
    default:
      return null;
  }
}
