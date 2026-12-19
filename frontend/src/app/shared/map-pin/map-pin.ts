import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  effect,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';
import * as L from 'leaflet';

export interface Coords {
  lat: number;
  lng: number;
}

const DEFAULT_ZOOM = 13;
/** Lahore, from the wireframe: `10-site-form-map-pin.png`. */
const DEFAULT_CENTER: Coords = { lat: 31.47, lng: 74.38 };

// Leaflet loads marker-icon.png/.png2x/-shadow.png from a path derived from its
// own URL; under Angular's build pipeline that path would be wrong. Point it at
// our public copy (angular.json copies the images into dist/leaflet/).
L.Icon.Default.imagePath = '/leaflet/';

/**
 * Leaflet pin picker — the planned shared `<app-map>` from ui-design-system §5.6.
 * The caller controls the pin via the `coords` input; the user may also set it
 * by clicking the map or dragging the pin, which emits `pinMove`.
 */
@Component({
  selector: 'app-map-pin',
  template: '<div #host class="map-pin__host" tabindex="0" aria-label="Pin the location"></div>',
  styleUrl: './map-pin.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MapPin implements AfterViewInit {
  readonly coords = input<Coords | null>(null);
  readonly zoom = input<number>(DEFAULT_ZOOM);
  readonly pinMove = output<Coords>();

  private readonly host = viewChild.required<ElementRef<HTMLDivElement>>('host');
  private readonly destroy = inject(DestroyRef);

  private map: L.Map | null = null;
  private marker: L.Marker | null = null;

  constructor() {
    // Sync the marker whenever `coords` changes, once the map is up.
    effect(() => {
      const next = this.coords();
      if (!this.map || !next) return;
      const latLng = L.latLng(next.lat, next.lng);
      if (this.marker) {
        if (!this.marker.getLatLng().equals(latLng)) this.marker.setLatLng(latLng);
      } else {
        this.marker = L.marker(latLng, { draggable: true }).addTo(this.map);
        this.marker.on('dragend', () => {
          const { lat, lng } = this.marker!.getLatLng();
          this.pinMove.emit({ lat, lng });
        });
      }
    });
  }

  ngAfterViewInit(): void {
    const start = this.coords() ?? DEFAULT_CENTER;
    this.map = L.map(this.host().nativeElement, {
      center: [start.lat, start.lng],
      zoom: this.zoom(),
    });
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(this.map);

    this.map.on('click', (event: L.LeafletMouseEvent) => {
      this.pinMove.emit({ lat: event.latlng.lat, lng: event.latlng.lng });
    });

    this.destroy.onDestroy(() => {
      this.marker?.remove();
      this.map?.remove();
      this.marker = null;
      this.map = null;
    });
  }
}
