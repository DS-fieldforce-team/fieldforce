import * as L from 'leaflet';
import { CurrentLocationDto } from '../../core/api/models';
import { timeAgo } from './time-ago';

const TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const TILE_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
/** Pakistan, shown until the first staff member appears. */
const DEFAULT_CENTRE: L.LatLngTuple = [30.3753, 69.3451];
const DEFAULT_ZOOM = 5;
const MAX_FIT_ZOOM = 15;
const FIT_PADDING: L.PointTuple = [32, 32];
const MARKER_SIZE: L.PointTuple = [40, 40];

/** "Usman Ali" → "UA". */
export function initials(fullName: string): string {
  return fullName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('');
}

function element(tag: string, className: string, text: string): HTMLElement {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

/** Built from text nodes, never HTML strings, so a name or job title cannot inject markup. */
function popupContent(position: CurrentLocationDto, now: Date): HTMLElement {
  const box = element('div', 'staff-popup', '');
  box.append(
    element('strong', 'staff-popup-name', position.user.fullName),
    element('span', '', position.currentJob?.title ?? 'No job started'),
    element('span', 'staff-popup-seen', `Seen ${timeAgo(position.recordedAt, now)}`),
  );
  return box;
}

function markerIcon(position: CurrentLocationDto): L.DivIcon {
  const onJob = position.currentJob !== null;
  return L.divIcon({
    html: element('span', `staff-pin${onJob ? ' on-job' : ''}`, initials(position.user.fullName)),
    className: 'staff-marker',
    iconSize: MARKER_SIZE,
  });
}

/** The Leaflet map: one marker per on-duty staff member, kept in step with the latest positions. */
export class StaffMap {
  private readonly map: L.Map;
  private readonly markers = new Map<number, L.Marker>();
  private fitted = false;

  constructor(container: HTMLElement) {
    this.map = L.map(container).setView(DEFAULT_CENTRE, DEFAULT_ZOOM);
    L.tileLayer(TILE_URL, { attribution: TILE_ATTRIBUTION, maxZoom: 19 }).addTo(this.map);
  }

  /** Add, move and remove markers to match `positions`. Pans to fit them only the first time. */
  update(positions: readonly CurrentLocationDto[], now: Date): void {
    const present = new Set(positions.map((p) => p.user.id));
    for (const [id, marker] of this.markers) {
      if (!present.has(id)) {
        marker.remove();
        this.markers.delete(id);
      }
    }
    for (const position of positions) this.show(position, now);
    if (!this.fitted && positions.length > 0) {
      this.fitted = true;
      this.map.fitBounds(L.latLngBounds(positions.map((p) => L.latLng(p.latitude, p.longitude))), {
        padding: FIT_PADDING,
        maxZoom: MAX_FIT_ZOOM,
      });
    }
  }

  /** Release the map and its listeners. */
  destroy(): void {
    this.map.remove();
    this.markers.clear();
  }

  private show(position: CurrentLocationDto, now: Date): void {
    const latLng = L.latLng(position.latitude, position.longitude);
    const popup = popupContent(position, now);
    const existing = this.markers.get(position.user.id);
    if (existing) {
      existing.setLatLng(latLng).setIcon(markerIcon(position)).setPopupContent(popup);
      return;
    }
    const marker = L.marker(latLng, {
      icon: markerIcon(position),
      title: position.user.fullName,
      alt: position.user.fullName,
    })
      .bindPopup(popup)
      .addTo(this.map);
    this.markers.set(position.user.id, marker);
  }
}
