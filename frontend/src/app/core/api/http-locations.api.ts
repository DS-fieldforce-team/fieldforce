import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { LocationsApi } from './locations.api';
import { CurrentLocationDto, LocationPing } from './models';

/** The real /api/locations calls (docs/api-contract.md §Duty and location). */
@Injectable()
export class HttpLocationsApi extends LocationsApi {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiBaseUrl}/locations`;

  /** Send one position reading; the API answers 202, or 403 NOT_ON_DUTY. */
  post(ping: LocationPing): Observable<void> {
    return this.http.post<void>(this.url, ping);
  }

  /** The latest position of everyone who is on duty. Planners and Admins only. */
  current(): Observable<CurrentLocationDto[]> {
    return this.http.get<CurrentLocationDto[]>(`${this.url}/current`);
  }
}
