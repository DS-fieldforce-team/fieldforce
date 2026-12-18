import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';

/** One on-duty staff member's latest position (GET /locations/current, docs/api-contract.md). */
export interface StaffPosition {
  user: { id: number; fullName: string };
  latitude: number;
  longitude: number;
  /** ISO-8601 UTC time of the reading. */
  recordedAt: string;
  /** The job the person has Started; left out by the API when there is none. */
  currentJob?: { id: number; title: string };
}

/** Where on-duty staff are now. Planners and Admins only. */
@Injectable({ providedIn: 'root' })
export class LocationService {
  private readonly http = inject(HttpClient);

  /** The latest position of everyone who is on duty. */
  current(): Observable<StaffPosition[]> {
    return this.http.get<StaffPosition[]>(`${environment.apiBaseUrl}/locations/current`);
  }
}
