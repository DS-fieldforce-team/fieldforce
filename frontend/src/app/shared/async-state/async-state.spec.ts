import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { AsyncState, AsyncStateValue } from './async-state';

@Component({
  imports: [AsyncState],
  template: `
    <app-async-state
      [state]="state"
      [emptyMessage]="emptyMessage"
      [errorMessage]="errorMessage"
      [correlationId]="correlationId"
      (retry)="onRetry()"
    >
      <p class="data">Payload</p>
      <button empty-action class="cta">New thing</button>
    </app-async-state>
  `,
})
class Host {
  state: AsyncStateValue = 'loading';
  emptyMessage = 'No rows yet.';
  errorMessage = 'Boom.';
  correlationId: string | null = 'req-123';
  retried = 0;
  onRetry() {
    this.retried += 1;
  }
}

describe('AsyncState', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  function render(initial: AsyncStateValue) {
    const fixture = TestBed.createComponent(Host);
    fixture.componentInstance.state = initial;
    fixture.detectChanges();
    return fixture;
  }

  it('shows a skeleton while loading and hides the default content', () => {
    const fixture = render('loading');
    expect(fixture.debugElement.query(By.css('.skeleton'))).toBeTruthy();
    expect(fixture.debugElement.query(By.css('.data'))).toBeFalsy();
  });

  it('adds "Still loading…" after 10 seconds of loading', () => {
    const fixture = render('loading');
    expect(fixture.nativeElement.textContent).not.toContain('Still loading');
    vi.advanceTimersByTime(10_000);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Still loading');
  });

  it('shows the empty message and the projected [empty-action]', () => {
    const fixture = render('empty');
    const empty = fixture.debugElement.query(By.css('.state--empty'));
    expect(empty.nativeElement.textContent).toContain('No rows yet.');
    expect(fixture.debugElement.query(By.css('.cta'))).toBeTruthy();
  });

  it('shows the error message, correlation id and emits retry on click', () => {
    const fixture = render('error');
    const err = fixture.debugElement.query(By.css('.state--error'));
    expect(err.nativeElement.textContent).toContain('Boom.');
    expect(err.nativeElement.textContent).toContain('req-123');
    fixture.debugElement.query(By.css('.state__retry')).nativeElement.click();
    expect(fixture.componentInstance.retried).toBe(1);
  });

  it('renders the default content slot when state is ready', () => {
    const fixture = render('ready');
    expect(fixture.debugElement.query(By.css('.data'))).toBeTruthy();
    expect(fixture.debugElement.query(By.css('.state'))).toBeFalsy();
  });
});
