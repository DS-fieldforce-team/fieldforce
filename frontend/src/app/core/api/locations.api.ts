import { Observable } from 'rxjs';
import { CurrentLocationDto, LocationPing } from './models';

/** /api/locations — docs/api-contract.md §Duty and location. */
export abstract class LocationsApi {
  abstract post(ping: LocationPing): Observable<void>;
  abstract current(): Observable<CurrentLocationDto[]>;
}
