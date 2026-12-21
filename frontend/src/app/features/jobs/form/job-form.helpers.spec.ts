import { FormBuilder, FormGroup } from '@angular/forms';
import { JobDto, JobStatus, Priority } from '../../../core/api/models';
import {
  dtoToFormValue,
  formValueToCreate,
  relativeTime,
  trimSeconds,
  windowValidator,
} from './job-form.helpers';

function makeFormGroup(start: string, end: string): FormGroup {
  return new FormBuilder().nonNullable.group(
    { windowStart: [start], windowEnd: [end] },
    { validators: windowValidator },
  );
}

describe('windowValidator', () => {
  it('passes when end is strictly later than start', () => {
    expect(makeFormGroup('09:00', '10:00').errors).toBeNull();
  });

  it('fails when end equals start', () => {
    expect(makeFormGroup('10:00', '10:00').errors).toEqual({ windowOutOfOrder: true });
  });

  it('fails when end is earlier than start', () => {
    expect(makeFormGroup('11:00', '10:30').errors).toEqual({ windowOutOfOrder: true });
  });

  it('passes while either input is still empty', () => {
    expect(makeFormGroup('', '10:30').errors).toBeNull();
  });
});

describe('trimSeconds', () => {
  it('cuts the seconds from an HH:MM:SS value', () => {
    expect(trimSeconds('09:00:00')).toBe('09:00');
  });
  it('passes through HH:MM unchanged', () => {
    expect(trimSeconds('09:00')).toBe('09:00');
  });
});

describe('dtoToFormValue / formValueToCreate', () => {
  const DTO: JobDto = {
    id: 1,
    title: 'Pump check',
    description: 'Check pressure',
    site: {
      id: 3,
      customerId: 2,
      name: 'Ferozepur Rd',
      address: '',
      latitude: 0,
      longitude: 0,
      customer: { id: 2, name: 'Nishat Mills', contactName: '', phone: '', email: '' },
    },
    jobDate: '2026-12-14',
    windowStart: '09:00:00',
    windowEnd: '10:00:00',
    priority: Priority.High,
    assignedTo: { id: 7, fullName: 'Usman Ali' },
    status: JobStatus.Assigned,
    failureReason: null,
    isOverdue: false,
    version: 2,
  };

  it('pulls every form field from a job DTO', () => {
    const value = dtoToFormValue(DTO);
    expect(value).toEqual({
      title: 'Pump check',
      description: 'Check pressure',
      siteId: 3,
      priority: Priority.High,
      jobDate: '2026-12-14',
      windowStart: '09:00',
      windowEnd: '10:00',
      assignedTo: 7,
    });
  });

  it('builds a JobCreate from the form value with HH:MM:SS times', () => {
    const create = formValueToCreate(dtoToFormValue(DTO));
    expect(create).toEqual({
      title: 'Pump check',
      description: 'Check pressure',
      siteId: 3,
      jobDate: '2026-12-14',
      windowStart: '09:00:00',
      windowEnd: '10:00:00',
      priority: Priority.High,
      assignedTo: 7,
    });
  });
});

describe('relativeTime', () => {
  const NOW = new Date('2026-12-15T12:00:00Z');

  it('shows "just now" for a moment ago', () => {
    expect(relativeTime('2026-12-15T11:59:50Z', NOW)).toBe('just now');
  });

  it('shows "N minutes ago" for intra-hour', () => {
    expect(relativeTime('2026-12-15T11:58:00Z', NOW)).toBe('2 minutes ago');
    expect(relativeTime('2026-12-15T11:59:00Z', NOW)).toBe('1 minute ago');
  });

  it('shows "N hours ago" for intra-day', () => {
    expect(relativeTime('2026-12-15T10:00:00Z', NOW)).toBe('2 hours ago');
  });
});
