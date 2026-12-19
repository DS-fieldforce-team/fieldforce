import { TestBed } from '@angular/core/testing';
import { NEVER, of, throwError } from 'rxjs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { JobsApi } from '../../core/api/jobs.api';
import { DutyApi } from '../../core/api/duty.api';
import { LocationsApi } from '../../core/api/locations.api';
import { buildSeed } from '../../core/api/mock/mock-data';
import { JobStatus } from '../../core/api/models';
import { ConfirmDialogService, SnackbarService } from '../../shared';
import { installFakeGeolocation } from './fake-geolocation';
import { MyDay } from './my-day';

describe('My day', () => {
  const assigned = { ...buildSeed().jobs[0], status: JobStatus.Assigned };
  const ask = vi.fn();
  const jobs = { fail: vi.fn(), getMine: vi.fn(), start: vi.fn() };
  const duty = { me: vi.fn(), start: vi.fn(), end: vi.fn() };
  const toast = { success: vi.fn(), error: vi.fn() };
  let geo: ReturnType<typeof installFakeGeolocation>;
  beforeEach(() => {
    vi.resetAllMocks();
    geo = installFakeGeolocation();
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 11, 19, 0, 15));
    vi.stubGlobal('isSecureContext', true);
    jobs.getMine.mockReturnValue(of([assigned]));
    duty.me.mockReturnValue(of({ onDuty: true }));
    TestBed.configureTestingModule({
      providers: [
        { provide: ConfirmDialogService, useValue: { ask } },
        { provide: JobsApi, useValue: jobs },
        { provide: DutyApi, useValue: duty },
        { provide: LocationsApi, useValue: { post: vi.fn(() => of(undefined)) } },
        { provide: SnackbarService, useValue: toast },
      ],
    });
  });
  afterEach(() => {
    TestBed.resetTestingModule(); // destroys the page while the fake geolocation still exists
    geo.remove();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('does not offer actions on terminal jobs', () => {
    jobs.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Completed }]));
    const { fixture, page } = render();
    page.querySelector<HTMLButtonElement>('h2 button')?.click();
    fixture.detectChanges();
    expect(page.textContent).toContain('Directions');
    expect(page.querySelector('footer button')).toBeNull();
  });

  it.each([true, false])(
    'requires details and respects failure confirmation %s',
    async (approved) => {
      ask.mockResolvedValue(approved);
      jobs.fail.mockReturnValue(of({}));
      jobs.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Started }]));
      const { fixture, page } = render();
      const click = (selector: string) => {
        page.querySelector<HTMLElement>(selector)!.click();
        fixture.detectChanges();
      };
      click('h2 button');
      click('.danger');
      click('input[type=radio]');
      const reason = page.querySelector('textarea')!;
      for (const value of ['     ', '  No answer  ']) {
        reason.value = value;
        reason.dispatchEvent(new Event('input'));
        fixture.detectChanges();
        expect(page.querySelector<HTMLButtonElement>('.fail')!.disabled).toBe(!value.trim());
      }
      click('.fail');
      await fixture.whenStable();
      if (approved) {
        expect(jobs.fail).toHaveBeenCalledWith(assigned.id, {
          reason: 'Customer not on site: No answer',
        });
        expect(toast.success).toHaveBeenCalled();
      } else expect(jobs.fail).not.toHaveBeenCalled();
    },
  );
  function render() {
    const fixture = TestBed.createComponent(MyDay);
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    return { fixture, page };
  }

  it('uses the local date and starts the first scheduled job', () => {
    jobs.start.mockReturnValue(of({}));
    const { page, fixture } = render();
    expect(jobs.getMine).toHaveBeenCalledWith('2026-12-19');
    jobs.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Started }]));
    page.querySelector('footer button')?.dispatchEvent(new MouseEvent('click'));
    expect(jobs.start).toHaveBeenCalledWith(assigned.id, {});
    fixture.detectChanges();

    page.querySelector<HTMLButtonElement>('footer button')?.click();
    fixture.detectChanges();
    expect(page.querySelector('a[href^="tel:"]')?.getAttribute('href')).toBe(
      'tel:' + assigned.site.customer.phone,
    );
    expect(page.textContent).toContain('Mark as failed');
  });

  it('shows a warning and blocks duty changes on insecure connections', () => {
    vi.stubGlobal('isSecureContext', false);
    const { page } = render();
    expect(page.textContent).toContain('Open this app from the HTTPS link');
    const toggle = page.querySelector<HTMLButtonElement>('.duty button')!;
    expect(toggle.disabled).toBe(true);
    toggle.click();
    expect(duty.end).not.toHaveBeenCalled();
  });

  it('keeps duty available on an empty day and reports failed changes', () => {
    jobs.getMine.mockReturnValue(of([]));
    duty.end.mockReturnValue(throwError(() => new Error('offline')));
    const { page } = render();
    expect(page.textContent).toContain('No jobs scheduled');
    page.querySelector<HTMLButtonElement>('.duty button')?.click();
    expect(toast.error).toHaveBeenCalled();
  });

  it('shows loading while waiting for jobs', () => {
    jobs.getMine.mockReturnValue(NEVER);
    expect(render().page.querySelector('[role=status]')).toBeTruthy();
  });

  it('retries a failed load and hides start while off duty', () => {
    jobs.getMine.mockReturnValueOnce(throwError(() => new Error('offline')));
    duty.me.mockReturnValue(of({ onDuty: false }));
    const { fixture, page } = render();
    expect(page.textContent).toContain('Could not load');
    page.querySelector('button')?.click();
    fixture.detectChanges();
    expect(page.textContent).toContain(assigned.title);
    expect(page.querySelector('footer')).toBeNull();
  });

  it('shares the location while on duty and stops when the page is left', () => {
    const { fixture, page } = render();
    expect(page.textContent).toContain('ON DUTY — location shared');
    expect(geo.watchesStarted).toBe(1);
    fixture.destroy();
    expect(geo.clearedWatchIds).toHaveLength(1);
  });

  it('keeps sharing the location while a job is open', () => {
    const { fixture, page } = render();
    page.querySelector<HTMLButtonElement>('h2 button')!.click();
    fixture.detectChanges();
    expect(page.querySelector('app-job-detail')).not.toBeNull();
    expect(page.textContent).toContain('ON DUTY — location shared');
    expect(geo.watchesStarted).toBe(1);
    expect(geo.clearedWatchIds).toEqual([]);
  });

  it('never watches the location while off duty', () => {
    duty.me.mockReturnValue(of({ onDuty: false }));
    const { page } = render();
    expect(page.textContent).not.toContain('ON DUTY');
    expect(geo.watchesStarted).toBe(0);
  });
});
