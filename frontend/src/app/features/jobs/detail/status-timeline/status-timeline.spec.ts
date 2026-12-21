import { TestBed } from '@angular/core/testing';
import { JobHistoryEntry, JobStatus } from '../../../../core/api/models';
import { StatusTimeline } from './status-timeline';

const ENTRIES: JobHistoryEntry[] = [
  {
    oldStatus: null,
    newStatus: JobStatus.Created,
    changedBy: 'Bilal (planner)',
    changedAt: '2026-12-12T16:32:00Z',
    note: null,
  },
  {
    oldStatus: JobStatus.Created,
    newStatus: JobStatus.Assigned,
    changedBy: 'Bilal (planner)',
    changedAt: '2026-12-12T16:40:00Z',
    note: 'Assigned to Usman Ali',
  },
];

describe('StatusTimeline', () => {
  function render(entries: JobHistoryEntry[]) {
    const fixture = TestBed.createComponent(StatusTimeline);
    fixture.componentRef.setInput('entries', entries);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('renders entries newest-first', () => {
    const host = render(ENTRIES);
    const statuses = Array.from(host.querySelectorAll('.timeline__status')).map((el) =>
      el.textContent?.trim(),
    );
    expect(statuses).toEqual(['Assigned', 'Created']);
  });

  it('shows the note when the entry has one', () => {
    const host = render(ENTRIES);
    const notes = Array.from(host.querySelectorAll('.timeline__note')).map((el) =>
      el.textContent?.trim(),
    );
    expect(notes).toEqual(['Assigned to Usman Ali']);
  });

  it('shows the empty line and keeps the footer when the history is empty', () => {
    const host = render([]);
    expect(host.querySelector('.timeline__empty')?.textContent).toContain('No status changes yet.');
    expect(host.querySelector('.timeline__footer')?.textContent).toContain('never edited');
  });
});
