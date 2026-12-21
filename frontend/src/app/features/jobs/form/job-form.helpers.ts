import { AbstractControl, ValidationErrors } from '@angular/forms';
import { JobCreate, JobDto, Priority } from '../../../core/api/models';

/** The reactive form's shape — one field per control, all strings for form-friendliness. */
export interface JobFormValue {
  title: string;
  description: string;
  siteId: number | null;
  priority: Priority;
  jobDate: string;
  windowStart: string;
  windowEnd: string;
  assignedTo: number | null;
}

/** Cross-field validator: end time must be strictly later than start. */
export function windowValidator(group: AbstractControl): ValidationErrors | null {
  const start = group.get('windowStart')?.value;
  const end = group.get('windowEnd')?.value;
  if (!start || !end) return null;
  return end > start ? null : { windowOutOfOrder: true };
}

/** Normalise an API time (`HH:MM:SS`) to the browser's `<input type="time">` (`HH:MM`). */
export function trimSeconds(hhmmss: string | null | undefined): string {
  if (!hhmmss) return '';
  return hhmmss.length >= 5 ? hhmmss.slice(0, 5) : hhmmss;
}

/** Project a JobDto back onto the form's value shape. */
export function dtoToFormValue(job: JobDto): JobFormValue {
  return {
    title: job.title,
    description: job.description,
    siteId: job.site.id,
    priority: job.priority,
    jobDate: job.jobDate,
    windowStart: trimSeconds(job.windowStart),
    windowEnd: trimSeconds(job.windowEnd),
    assignedTo: job.assignedTo?.id ?? null,
  };
}

/** Project the form value into the API's create shape. */
export function formValueToCreate(value: JobFormValue): JobCreate {
  if (value.siteId === null) throw new Error('siteId is required to build a JobCreate');
  return {
    title: value.title.trim(),
    description: value.description.trim(),
    siteId: value.siteId,
    jobDate: value.jobDate,
    windowStart: value.windowStart.length === 5 ? `${value.windowStart}:00` : value.windowStart,
    windowEnd: value.windowEnd.length === 5 ? `${value.windowEnd}:00` : value.windowEnd,
    priority: value.priority,
    assignedTo: value.assignedTo ?? null,
  };
}

/**
 * "2 minutes ago" / "just now" / "1 hour ago" / "3 Dec" — small relative time
 * helper for the conflict banner. Keeps the component free of Intl juggling.
 */
export function relativeTime(at: string, now: Date = new Date()): string {
  const then = new Date(at);
  if (Number.isNaN(then.getTime())) return '';
  const diffSec = Math.max(0, Math.round((now.getTime() - then.getTime()) / 1000));
  if (diffSec < 30) return 'just now';
  if (diffSec < 60) return `${diffSec} seconds ago`;
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin} minute${diffMin === 1 ? '' : 's'} ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr} hour${diffHr === 1 ? '' : 's'} ago`;
  return then.toLocaleDateString();
}
