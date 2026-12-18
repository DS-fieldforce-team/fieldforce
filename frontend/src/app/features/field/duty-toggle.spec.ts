import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { DutyToggle } from './duty-toggle';
import {
  FAKE_WATCH_ID,
  fakePosition,
  fakePositionError,
  installFakeGeolocation,
} from './fake-geolocation';
import { LOCATION_DENIED_MESSAGE } from './location-sharing.service';

const ON_DUTY = { onDuty: true, startedAt: '2026-12-18T04:00:00Z' };
const OFF_DUTY = { onDuty: false, startedAt: null };

describe('DutyToggle', () => {
  let backend: HttpTestingController;
  let geo: ReturnType<typeof installFakeGeolocation>;
  let fixture: ComponentFixture<DutyToggle>;

  beforeEach(() => {
    geo = installFakeGeolocation();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    backend = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(DutyToggle);
    fixture.detectChanges();
  });

  afterEach(() => {
    backend.verify();
    TestBed.resetTestingModule(); // destroys the component while the fake still exists
    geo.remove();
  });

  const page = () => fixture.nativeElement as HTMLElement;
  const button = () => page().querySelector('button') as HTMLButtonElement;

  /** Let the pending promise and the effect run, then draw the screen. */
  async function settle() {
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function openWith(status: { onDuty: boolean; startedAt: string | null }) {
    backend.expectOne('/api/duty/me').flush(status);
    await settle();
  }

  it('says it is checking until the API answers, and does not watch the position', () => {
    expect(page().textContent).toContain('Checking your duty status');
    expect(geo.watchesStarted).toBe(0);
    backend.expectOne('/api/duty/me').flush(OFF_DUTY);
  });

  it('offers Retry when the status cannot be loaded', async () => {
    backend.expectOne('/api/duty/me').flush(null, { status: 500, statusText: 'Server Error' });
    await settle();
    expect(page().querySelector('[role="alert"]')!.textContent).toContain('Something went wrong');
    button().click();
    backend.expectOne('/api/duty/me').flush(OFF_DUTY);
    await settle();
    expect(page().textContent).toContain('Off duty');
  });

  it('shows off duty and never watches the position while off duty', async () => {
    await openWith(OFF_DUTY);
    expect(page().textContent).toContain('Off duty');
    expect(button().textContent).toContain('Go on duty');
    expect(geo.watchesStarted).toBe(0);
  });

  it('shows the ON DUTY banner and watches the position when already on duty', async () => {
    await openWith(ON_DUTY);
    expect(page().textContent).toContain('ON DUTY — location shared');
    expect(button().textContent).toContain('Go off duty');
    expect(geo.watchesStarted).toBe(1);
  });

  it('goes on duty and starts watching, then goes off duty and clears the watch', async () => {
    await openWith(OFF_DUTY);

    button().click();
    backend.expectOne('/api/duty/start').flush(ON_DUTY);
    await settle();
    expect(page().textContent).toContain('ON DUTY — location shared');
    expect(geo.watchesStarted).toBe(1);

    button().click();
    backend.expectOne('/api/duty/end').flush(OFF_DUTY);
    await settle();
    expect(page().textContent).toContain('Off duty');
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });

  it('disables the button while a request is in flight', async () => {
    await openWith(OFF_DUTY);
    button().click();
    fixture.detectChanges();
    expect(button().disabled).toBe(true);
    backend.expectOne('/api/duty/start').flush(ON_DUTY);
    await settle();
    expect(button().disabled).toBe(false);
  });

  it('stays on duty and shows an error when going off duty fails', async () => {
    await openWith(ON_DUTY);
    button().click();
    backend.expectOne('/api/duty/end').flush(null, { status: 500, statusText: 'Server Error' });
    await settle();
    expect(page().querySelector('[role="alert"]')!.textContent).toContain('go off duty');
    expect(page().textContent).toContain('ON DUTY');
    expect(geo.clearedWatchIds).toEqual([]);
  });

  it('sends the watched position to the API while on duty', async () => {
    await openWith(ON_DUTY);
    geo.deliver(fakePosition(24.86, Date.now()));
    backend.expectOne('/api/locations').flush(null, { status: 202, statusText: 'Accepted' });
    await settle();
    expect(page().textContent).toContain('ON DUTY — location shared');
  });

  it('switches to off duty and clears the watch when the API says NOT_ON_DUTY', async () => {
    await openWith(ON_DUTY);
    geo.deliver(fakePosition(24.86, Date.now()));
    backend
      .expectOne('/api/locations')
      .flush({ code: 'NOT_ON_DUTY' }, { status: 403, statusText: 'Forbidden' });
    await settle();
    expect(page().textContent).toContain('Off duty');
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });

  it('says the location is not shared when permission is denied, and can try again', async () => {
    await openWith(ON_DUTY);
    geo.fail(fakePositionError(1));
    await settle();
    expect(page().textContent).toContain('ON DUTY — location not shared');
    expect(page().textContent).toContain(LOCATION_DENIED_MESSAGE);
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);

    const retry = page().querySelector('.message button') as HTMLButtonElement;
    retry.click();
    await settle();
    expect(geo.watchesStarted).toBe(2);
  });

  it('clears the watch when the component is destroyed while on duty', async () => {
    await openWith(ON_DUTY);
    fixture.destroy();
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });
});
