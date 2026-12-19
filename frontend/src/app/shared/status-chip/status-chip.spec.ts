import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { JobStatus } from '../../core/api/models';
import { StatusChip } from './status-chip';

describe('StatusChip', () => {
  function render(status: JobStatus, size: 'sm' | 'md' = 'md') {
    const fixture = TestBed.createComponent(StatusChip);
    fixture.componentRef.setInput('status', status);
    fixture.componentRef.setInput('size', size);
    fixture.detectChanges();
    return fixture;
  }

  it.each([
    [JobStatus.Created, 'Created', 'chip--created'],
    [JobStatus.Assigned, 'Assigned', 'chip--assigned'],
    [JobStatus.Started, 'Started', 'chip--started'],
    [JobStatus.Completed, 'Completed', 'chip--completed'],
    [JobStatus.Failed, 'Failed', 'chip--failed'],
  ])('renders %s with the right label, class and icon', (status, label, className) => {
    const fixture = render(status);
    const chip = fixture.debugElement.query(By.css('.chip'));
    expect(chip.nativeElement.textContent).toContain(label);
    expect(chip.nativeElement.classList).toContain(className);
    // Status must never be colour alone (ui-design-system §2.2): icon is mandatory.
    expect(fixture.debugElement.query(By.css('svg path'))).toBeTruthy();
  });

  it('exposes an accessible status label for screen readers', () => {
    const fixture = render(JobStatus.Assigned);
    const chip = fixture.debugElement.query(By.css('.chip'));
    expect(chip.attributes['role']).toBe('status');
    expect(chip.attributes['aria-label']).toBe('Status: Assigned');
  });

  it('switches size class based on the size input', () => {
    const fixture = render(JobStatus.Created, 'sm');
    expect(fixture.debugElement.query(By.css('.chip--sm'))).toBeTruthy();
  });
});
