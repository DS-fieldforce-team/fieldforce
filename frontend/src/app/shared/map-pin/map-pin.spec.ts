import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Coords, MapPin } from './map-pin';

// Capture the handlers Leaflet is wired up with so the tests can fire events
// without spinning up a real tile layer.
const mapHandlers: Record<string, (e: unknown) => void> = {};
const markerHandlers: Record<string, () => void> = {};
let markerLatLng = { lat: 0, lng: 0 };

vi.mock('leaflet', () => {
  const latLng = (lat: number, lng: number) => ({
    lat,
    lng,
    equals: (other: { lat: number; lng: number }) => other.lat === lat && other.lng === lng,
  });
  const map = {
    setView: vi.fn().mockReturnThis(),
    on: vi.fn((event: string, cb: (e: unknown) => void) => {
      mapHandlers[event] = cb;
    }),
    remove: vi.fn(),
  };
  const marker = {
    addTo: vi.fn().mockReturnThis(),
    on: vi.fn((event: string, cb: () => void) => {
      markerHandlers[event] = cb;
    }),
    setLatLng: vi.fn((ll: { lat: number; lng: number }) => {
      markerLatLng = ll;
    }),
    getLatLng: () => markerLatLng,
    remove: vi.fn(),
  };
  return {
    map: vi.fn(() => map),
    marker: vi.fn((ll: { lat: number; lng: number }) => {
      markerLatLng = ll;
      return marker;
    }),
    tileLayer: vi.fn(() => ({ addTo: vi.fn() })),
    latLng: vi.fn(latLng),
    Icon: { Default: { imagePath: '/leaflet/' } },
  };
});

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
  beforeEach(() => {
    for (const k of Object.keys(mapHandlers)) delete mapHandlers[k];
    for (const k of Object.keys(markerHandlers)) delete markerHandlers[k];
    markerLatLng = { lat: 0, lng: 0 };
  });

  it('creates a Leaflet map once the view is ready', async () => {
    TestBed.configureTestingModule({ imports: [TestHost] });
    const fixture = TestBed.createComponent(TestHost);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const L = await import('leaflet');
    expect(L.map).toHaveBeenCalledOnce();
    expect(L.tileLayer).toHaveBeenCalledOnce();
    expect(mapHandlers['click']).toBeDefined();
  });

  it('emits pinMove when the user clicks the map', async () => {
    TestBed.configureTestingModule({ imports: [TestHost] });
    const fixture = TestBed.createComponent(TestHost);
    fixture.detectChanges();
    await fixture.whenStable();
    mapHandlers['click']({ latlng: { lat: 10, lng: 20 } });
    expect(fixture.componentInstance.moves).toEqual([{ lat: 10, lng: 20 }]);
  });

  it('moves the marker when the coords input changes', async () => {
    TestBed.configureTestingModule({ imports: [TestHost] });
    const fixture = TestBed.createComponent(TestHost);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.componentInstance.coords.set({ lat: 40, lng: 50 });
    fixture.detectChanges();
    expect(markerLatLng).toEqual(expect.objectContaining({ lat: 40, lng: 50 }));
  });
});
