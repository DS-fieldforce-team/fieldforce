import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { Priority } from '../../core/api/models';
import { PriorityBadge } from './priority-badge';

function render(priority: Priority, overdue = false) {
  TestBed.configureTestingModule({});
  const fixture = TestBed.createComponent(PriorityBadge);
  fixture.componentRef.setInput('priority', priority);
  fixture.componentRef.setInput('overdue', overdue);
  fixture.detectChanges();
  return fixture;
}

describe('PriorityBadge', () => {
  it('renders nothing for Low priority', () => {
    const fixture = render(Priority.Low);
    expect(fixture.debugElement.query(By.css('.badge'))).toBeNull();
  });

  it('shows HIGH in amber for high priority', () => {
    const fixture = render(Priority.High);
    const badge = fixture.debugElement.query(By.css('.badge'));
    expect(badge.nativeElement.textContent.trim()).toBe('HIGH');
    expect(badge.nativeElement.classList.contains('badge--high')).toBe(true);
    expect(badge.nativeElement.getAttribute('aria-label')).toBe('High priority');
  });

  it('shows URGENT in red when the high job is overdue', () => {
    const fixture = render(Priority.High, true);
    const badge = fixture.debugElement.query(By.css('.badge'));
    expect(badge.nativeElement.textContent.trim()).toBe('URGENT');
    expect(badge.nativeElement.classList.contains('badge--urgent')).toBe(true);
  });
});
