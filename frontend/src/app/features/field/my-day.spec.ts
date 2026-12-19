import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { NEVER, of, throwError } from 'rxjs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FieldApi } from './field-api';
import { LocationsApi } from '../../core/api/locations.api';
import { buildSeed } from '../../core/api/mock/mock-data';
import { JobStatus } from '../../core/api/models';
import { ConfirmDialogService, SnackbarService } from '../../shared';
import { installFakeGeolocation } from './fake-geolocation';
import { AuthService } from '../../core/auth.service';
import { OutboxStore } from './outbox-store';
import { MyDay } from './my-day';

describe('My day', () => {
  const assigned = { ...buildSeed().jobs[0], status: JobStatus.Assigned };
  const ask = vi.fn();
  const api = { action: vi.fn(), getMine: vi.fn(), me: vi.fn(), duty: vi.fn() };
  const toast = { success: vi.fn(), error: vi.fn() };
  let geo: ReturnType<typeof installFakeGeolocation>;
  beforeEach(() => {
    vi.resetAllMocks();
    geo = installFakeGeolocation();
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 11, 19, 0, 15));
    vi.stubGlobal('isSecureContext', true);
    api.getMine.mockReturnValue(of([assigned]));
    api.me.mockReturnValue(of({ onDuty: true }));
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { user: () => ({ id: 7 }) } },
        { provide: OutboxStore, useValue: { list: async () => [] } },
        { provide: ConfirmDialogService, useValue: { ask } },
        { provide: FieldApi, useValue: api },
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
    api.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Completed }]));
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
      api.action.mockReturnValue(of({}));
      api.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Started }]));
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
        expect(api.action).toHaveBeenCalledWith(
          assigned.id,
          'fail',
          expect.any(String),
          'Customer not on site: No answer',
        );
        expect(toast.success).toHaveBeenCalled();
      } else expect(api.action).not.toHaveBeenCalled();
    },
  );
  it('keeps report notes as text in the editor (D5)', () => {
    api.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Started }]));
    const { fixture, page } = render();
    page.querySelector<HTMLButtonElement>('h2 button')!.click();
    fixture.detectChanges();
    page.querySelector<HTMLButtonElement>('app-job-detail .primary')!.click();
    fixture.detectChanges();
    const notes = page.querySelector('textarea')!;
    const text = '<script>alert(1)</script>';
    notes.value = text;
    notes.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(notes.value).toBe(text);
    expect(page.querySelector('script')).toBeNull();
  });
  function render() {
    const fixture = TestBed.createComponent(MyDay);
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    return { fixture, page };
  }

  it('uses the local date and starts the first scheduled job', () => {
    api.action.mockReturnValue(of({}));
    const { page, fixture } = render();
    expect(api.getMine).toHaveBeenCalledWith('2026-12-19');
    api.getMine.mockReturnValue(of([{ ...assigned, status: JobStatus.Started }]));
    page.querySelector('footer button')?.dispatchEvent(new MouseEvent('click'));
    expect(api.action).toHaveBeenCalledWith(assigned.id, 'start', expect.any(String), undefined);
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
    expect(api.duty).not.toHaveBeenCalled();
  });

  it('keeps duty available on an empty day and reports failed changes', () => {
    api.getMine.mockReturnValue(of([]));
    api.duty.mockReturnValue(throwError(() => new Error('offline')));
    const { page } = render();
    expect(page.textContent).toContain('No jobs scheduled');
    page.querySelector<HTMLButtonElement>('.duty button')?.click();
    expect(toast.error).toHaveBeenCalled();
  });

  it('switches to off duty when the server has closed the session', () => {
    api.action.mockReturnValue(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 403,
            error: { code: 'NOT_ON_DUTY', message: 'Not on duty' },
          }),
      ),
    );
    const { page, fixture } = render();
    api.me.mockReturnValue(of({ onDuty: false }));
    page.querySelector<HTMLButtonElement>('footer button')!.click();
    fixture.detectChanges();
    expect(toast.error).toHaveBeenCalledWith(
      'Your duty has ended. Go on duty again to start the job.',
    );
    expect(page.textContent).not.toContain('Start next job');
    expect(page.querySelector('.duty button')!.textContent).toContain('Go on duty');
  });

  it('shows loading while waiting for jobs', () => {
    api.getMine.mockReturnValue(NEVER);
    expect(render().page.querySelector('[role=status]')).toBeTruthy();
  });

  it('retries a failed load and hides start while off duty', () => {
    api.getMine.mockReturnValueOnce(throwError(() => new Error('offline')));
    api.me.mockReturnValue(of({ onDuty: false }));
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
    api.me.mockReturnValue(of({ onDuty: false }));
    const { page } = render();
    expect(page.textContent).not.toContain('ON DUTY');
    expect(geo.watchesStarted).toBe(0);
  });
});
