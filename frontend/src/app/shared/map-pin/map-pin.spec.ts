import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Coords, MapPin } from './map-pin';

// The factory is self-contained on purpose: vi.mock is hoisted above the imports, so it
// must not touch variables declared in this file (that made the suite order-dependent).
// The pieces the tests need are exposed on the mocked module as `__test`.
vi.mock('leaflet', () => {
  const state = {
    mapHandlers: {} as Record<string, (e: unknown) => void>,
    markerHandlers: {} as Record<string, () => void>,
    markerLatLng: { lat: 0, lng: 0 },
  };
  const latLng = (lat: number, lng: number) => ({
    lat,
    lng,
    equals: (other: { lat: number; lng: number }) => other.lat === lat && other.lng === lng,
  });
  const map = {
    setView: vi.fn().mockReturnThis(),
    on: vi.fn((event: string, cb: (e: unknown) => void) => {
      state.mapHandlers[event] = cb;
    }),
    remove: vi.fn(),
  };
  const marker = {
    addTo: vi.fn().mockReturnThis(),
    on: vi.fn((event: string, cb: () => void) => {
      state.markerHandlers[event] = cb;
    }),
    setLatLng: vi.fn((ll: { lat: number; lng: number }) => {
      state.markerLatLng = ll;
    }),
    getLatLng: () => state.markerLatLng,
    remove: vi.fn(),
  };
  const api = {
    map: vi.fn(() => map),
    marker: vi.fn((ll: { lat: number; lng: number }) => {
      state.markerLatLng = ll;
      return marker;
    }),
    tileLayer: vi.fn(() => ({ addTo: vi.fn() })),
    latLng: vi.fn(latLng),
    Icon: { Default: { imagePath: '/leaflet/' } },
    __test: { state },
  };
  return api;
});

interface Mocked {
  map: ReturnType<typeof vi.fn>;
  tileLayer: ReturnType<typeof vi.fn>;
  __test: {
    state: {
      mapHandlers: Record<string, (e: unknown) => void>;
      markerHandlers: Record<string, () => void>;
      markerLatLng: { lat: number; lng: number };
    };
  };
}
// Filled in beforeAll, once the mocked module has been loaded.
let leaflet: { state: Mocked['__test']['state']; api: Mocked };

@Component({
  selector: 'app-test-host',
  imports: [MapPin],
  template:
    '<app-map-pin [coords]="coords()" (pinMove)="onMove($event)" style="width:400px;height:300px"></app-map-pin>',
})
class TestHost {
  readonly coords = signal<Coords | null>({ lat: 31.47, lng: 74.38 });
  readonly moves: Coords[] = [];
  onMove(c: Coords) {
    this.moves.push(c);
  }
}

describe('MapPin', () => {
  beforeAll(async () => {
    const api = (await import('leaflet')) as unknown as Mocked;
    leaflet = { state: api.__test.state, api };
  });

  beforeEach(() => {
    const { mapHandlers, markerHandlers } = leaflet.state;
    for (const k of Object.keys(mapHandlers)) delete mapHandlers[k];
    for (const k of Object.keys(markerHandlers)) delete markerHandlers[k];
    leaflet.state.markerLatLng = { lat: 0, lng: 0 };
    vi.clearAllMocks();
  });

  it('creates a Leaflet map once the view is ready', async () => {
    TestBed.configureTestingModule({ imports: [TestHost] });
    const fixture = TestBed.createComponent(TestHost);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(leaflet.api.map).toHaveBeenCalledOnce();
    expect(leaflet.api.tileLayer).toHaveBeenCalledOnce();
    expect(leaflet.state.mapHandlers['click']).toBeDefined();
  });

  it('emits pinMove when the user clicks the map', async () => {
    TestBed.configureTestingModule({ imports: [TestHost] });
    const fixture = TestBed.createComponent(TestHost);
    fixture.detectChanges();
    await fixture.whenStable();
    leaflet.state.mapHandlers['click']({ latlng: { lat: 10, lng: 20 } });
    expect(fixture.componentInstance.moves).toEqual([{ lat: 10, lng: 20 }]);
  });

  it('moves the marker when the coords input changes', async () => {
    TestBed.configureTestingModule({ imports: [TestHost] });
    const fixture = TestBed.createComponent(TestHost);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.componentInstance.coords.set({ lat: 40, lng: 50 });
    fixture.detectChanges();
    expect(leaflet.state.markerLatLng).toEqual(expect.objectContaining({ lat: 40, lng: 50 }));
  });
});
