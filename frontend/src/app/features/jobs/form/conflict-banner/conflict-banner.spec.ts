import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { ConflictBanner, ConflictInfo } from './conflict-banner';

function render(info: ConflictInfo) {
  TestBed.configureTestingModule({});
  const fixture = TestBed.createComponent(ConflictBanner);
  fixture.componentRef.setInput('info', info);
  fixture.detectChanges();
  return fixture;
}

describe('ConflictBanner', () => {
  it('shows the actor, action, and relative time', () => {
    const minuteAgo = new Date(Date.now() - 2 * 60 * 1000).toISOString();
    const fixture = render({
      actor: 'Sara (planner)',
      action: 'assigned it to Hira Khan',
      at: minuteAgo,
    });
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Sara (planner)');
    expect(text).toContain('assigned it to Hira Khan');
    expect(text).toContain('minutes ago');
  });

  it('emits keepEditing when the secondary button is pressed', () => {
    const fixture = render({ actor: 'X', action: 'did something', at: null });
    let fired = false;
    fixture.componentInstance.keepEditing.subscribe(() => (fired = true));
    fixture.debugElement.query(By.css('.conflict__secondary')).nativeElement.click();
    expect(fired).toBe(true);
  });

  it('emits reload when the primary button is pressed', () => {
    const fixture = render({ actor: null, action: null, at: null });
    let fired = false;
    fixture.componentInstance.reload.subscribe(() => (fired = true));
    fixture.debugElement.query(By.css('.conflict__primary')).nativeElement.click();
    expect(fired).toBe(true);
  });
});
