import { TestBed } from '@angular/core/testing';
import { Observable, Subject, of, throwError } from 'rxjs';
import { LocationsApi } from '../../core/api/locations.api';
import { CurrentLocationDto } from '../../core/api/models';
import { LiveMap, POLL_INTERVAL_SECONDS } from './live-map';

const NOW = new Date('2026-12-15T09:42:00Z');
const POLL_MS = POLL_INTERVAL_SECONDS * 1000;

const usman: CurrentLocationDto = {
  user: { id: 4, fullName: 'Usman Ali' },
  latitude: 24.8607,
  longitude: 67.0011,
  recordedAt: '2026-12-15T09:40:00Z',
  currentJob: { id: 42, title: 'Boiler service' },
};
const sana: CurrentLocationDto = {
  user: { id: 5, fullName: 'Sana Noor' },
  latitude: 24.87,
  longitude: 67.02,
  recordedAt: '2026-12-15T09:38:00Z',
  currentJob: null,
};

function setTabVisibility(state: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state });
  document.dispatchEvent(new Event('visibilitychange'));
}

describe('LiveMap', () => {
  let current: ReturnType<typeof vi.fn<() => Observable<CurrentLocationDto[]>>>;

  function render(answer: () => Observable<CurrentLocationDto[]> = () => of([usman, sana])) {
    current = vi.fn(answer);
    TestBed.configureTestingModule({
      providers: [{ provide: LocationsApi, useValue: { current } }],
    });
    const fixture = TestBed.createComponent(LiveMap);
    fixture.detectChanges();
    vi.advanceTimersByTime(0);
    fixture.detectChanges();
    fixture.detectChanges();
    return fixture;
  }

  function page(fixture: ReturnType<typeof render>): HTMLElement {
    return fixture.nativeElement as HTMLElement;
  }

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(NOW);
    setTabVisibility('visible');
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('loads at once and then every 15 seconds', () => {
    render();
    expect(current).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(POLL_MS);
    expect(current).toHaveBeenCalledTimes(2);
    vi.advanceTimersByTime(POLL_MS);
    expect(current).toHaveBeenCalledTimes(3);
  });

  it('stops polling while the tab is hidden and refreshes at once when it is shown again', () => {
    render();
    setTabVisibility('hidden');
    vi.advanceTimersByTime(POLL_MS * 4);
    expect(current).toHaveBeenCalledTimes(1);

    setTabVisibility('visible');
    vi.advanceTimersByTime(0);
    expect(current).toHaveBeenCalledTimes(2);
    vi.advanceTimersByTime(POLL_MS);
    expect(current).toHaveBeenCalledTimes(3);
  });

  it('stops polling when the component is destroyed', () => {
    const fixture = render();
    fixture.destroy();
    vi.advanceTimersByTime(POLL_MS * 4);
    expect(current).toHaveBeenCalledTimes(1);
  });

  it('shows one marker for each person on duty', () => {
    const fixture = render();
    expect(page(fixture).querySelectorAll('.leaflet-marker-icon')).toHaveLength(2);
    expect(page(fixture).querySelectorAll('.map-list li')).toHaveLength(2);
    expect(page(fixture).querySelector('.map-sub')!.textContent).toContain('2 staff on duty');
  });

  it('moves a marker and removes it when the person goes off duty', () => {
    const answers = [[usman, sana], [{ ...usman, latitude: 24.9 }], []];
    const fixture = render(() => of(answers.shift() ?? []));
    vi.advanceTimersByTime(POLL_MS);
    fixture.detectChanges();
    fixture.detectChanges();
    expect(page(fixture).querySelectorAll('.leaflet-marker-icon')).toHaveLength(1);
    vi.advanceTimersByTime(POLL_MS);
    fixture.detectChanges();
    fixture.detectChanges();
    expect(page(fixture).querySelectorAll('.leaflet-marker-icon')).toHaveLength(0);
  });

  it('lists each person with their job and when they were last seen', () => {
    const text = page(render()).querySelector('.map-list')!.textContent;
    expect(text).toContain('Usman Ali');
    expect(text).toContain('Boiler service');
    expect(text).toContain('seen 2 min ago');
    expect(text).toContain('Sana Noor');
    expect(text).toContain('No job started');
  });

  it('opens a popup with the name, the job and the last-seen time', () => {
    const fixture = render();
    page(fixture).querySelector<HTMLElement>('.leaflet-marker-icon')!.click();
    const popup = page(fixture).querySelector('.leaflet-popup-content')!.textContent;
    expect(popup).toContain('Usman Ali');
    expect(popup).toContain('Boiler service');
    expect(popup).toContain('Seen 2 min ago');
  });

  it('says so when nobody is on duty', () => {
    const fixture = render(() => of([]));
    expect(page(fixture).textContent).toContain('Nobody is on duty right now');
    expect(page(fixture).querySelectorAll('.leaflet-marker-icon')).toHaveLength(0);
  });

  it('shows a loading message until the first answer arrives', () => {
    const answer = new Subject<CurrentLocationDto[]>();
    const fixture = render(() => answer);
    expect(page(fixture).querySelector('.state--loading')).not.toBeNull();
    answer.next([usman]);
    fixture.detectChanges();
    expect(page(fixture).querySelector('.state--loading')).toBeNull();
  });

  it('shows an error with a Retry button that loads again', () => {
    let fail = true;
    const fixture = render(() => (fail ? throwError(() => new Error('down')) : of([usman])));
    expect(page(fixture).querySelector('[role="alert"]')!.textContent).toContain("Couldn't load");

    fail = false;
    page(fixture).querySelector<HTMLButtonElement>('[role="alert"] .state__retry')!.click();
    fixture.detectChanges();
    expect(current).toHaveBeenCalledTimes(2);
    expect(page(fixture).querySelector('[role="alert"]')).toBeNull();
    expect(page(fixture).querySelectorAll('.map-list li')).toHaveLength(1);
  });

  it('keeps polling after a failed load', () => {
    let fail = true;
    const fixture = render(() => (fail ? throwError(() => new Error('down')) : of([usman])));
    fail = false;
    vi.advanceTimersByTime(POLL_MS);
    fixture.detectChanges();
    expect(page(fixture).querySelectorAll('.map-list li')).toHaveLength(1);
  });
});
