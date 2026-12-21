import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { SwUpdate } from '@angular/service-worker';
import { vi } from 'vitest';
import { App } from './app';

describe('App', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: SwUpdate, useValue: { isEnabled: false } }],
    });
  });

  it('shows only the cached shell on a cold offline launch', () => {
    const online = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    try {
      const fixture = TestBed.createComponent(App);
      fixture.detectChanges();
      expect(fixture.nativeElement.textContent).toContain("You're offline");
      expect(fixture.nativeElement.querySelector('router-outlet')).toBeNull();
    } finally {
      online.mockRestore();
    }
  });
  it('keeps the existing view when the network drops', () => {
    const fixture = TestBed.createComponent(App);
    window.dispatchEvent(new Event('offline'));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('router-outlet')).toBeTruthy();
  });
  it('creates the root component', () => {
    expect(TestBed.createComponent(App).componentInstance).toBeTruthy();
  });
});
