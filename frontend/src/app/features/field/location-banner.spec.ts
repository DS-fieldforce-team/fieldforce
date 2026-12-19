import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { of, throwError } from 'rxjs';
import { LocationsApi } from '../../core/api/locations.api';
import {
  FAKE_WATCH_ID,
  fakePosition,
  fakePositionError,
  installFakeGeolocation,
} from './fake-geolocation';
import { LocationBanner } from './location-banner';
import { LOCATION_DENIED_MESSAGE } from './location-sharing.service';

@Component({
  imports: [LocationBanner],
  template: '<app-location-banner [onDuty]="onDuty()" (notOnDuty)="onDuty.set(false)" />',
})
class Host {
  readonly onDuty = signal(false);
}

describe('LocationBanner', () => {
  const api = { post: vi.fn() };
  let geo: ReturnType<typeof installFakeGeolocation>;
  let fixture: ComponentFixture<Host>;

  beforeEach(() => {
    api.post.mockReset().mockReturnValue(of(undefined));
    geo = installFakeGeolocation();
    TestBed.configureTestingModule({ providers: [{ provide: LocationsApi, useValue: api }] });
    fixture = TestBed.createComponent(Host);
    fixture.detectChanges();
  });

  afterEach(() => {
    TestBed.resetTestingModule(); // destroys the banner while the fake still exists
    geo.remove();
  });

  const page = () => fixture.nativeElement as HTMLElement;

  async function setOnDuty(onDuty: boolean) {
    fixture.componentInstance.onDuty.set(onDuty);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('shows nothing and watches nothing while off duty', () => {
    expect(page().textContent?.trim()).toBe('');
    expect(geo.watchesStarted).toBe(0);
  });

  it('shows the ON DUTY banner and watches the position when on duty', async () => {
    await setOnDuty(true);
    expect(page().textContent).toContain('ON DUTY — location shared');
    expect(geo.watchesStarted).toBe(1);
  });

  it('sends the watched position while on duty', async () => {
    await setOnDuty(true);
    geo.deliver(fakePosition(24.86, Date.now()));
    expect(api.post).toHaveBeenCalledTimes(1);
  });

  it('clears the watch when the person goes off duty', async () => {
    await setOnDuty(true);
    await setOnDuty(false);
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
    expect(page().textContent?.trim()).toBe('');
  });

  it('clears the watch when the component is destroyed while on duty', async () => {
    await setOnDuty(true);
    fixture.destroy();
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });

  it('tells its parent to show off duty when the API says NOT_ON_DUTY', async () => {
    api.post.mockReturnValue(
      throwError(() => new HttpErrorResponse({ status: 403, error: { code: 'NOT_ON_DUTY' } })),
    );
    await setOnDuty(true);
    geo.deliver(fakePosition(24.86, Date.now()));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.componentInstance.onDuty()).toBe(false);
    expect(geo.clearedWatchIds).toEqual([FAKE_WATCH_ID]);
  });

  it('says the location is not shared when permission is denied, and can try again', async () => {
    await setOnDuty(true);
    geo.fail(fakePositionError(1));
    fixture.detectChanges();
    expect(page().textContent).toContain('ON DUTY — location not shared');
    expect(page().textContent).toContain(LOCATION_DENIED_MESSAGE);

    page().querySelector('button')!.click();
    fixture.detectChanges();
    expect(geo.watchesStarted).toBe(2);
    expect(page().textContent).toContain('ON DUTY — location shared');
  });
});
