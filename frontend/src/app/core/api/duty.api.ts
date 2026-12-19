import { Observable } from 'rxjs';
import { DutyStatusDto } from './models';

/** /api/duty — docs/api-contract.md §Duty and location. FieldStaff only. */
export abstract class DutyApi {
  abstract start(): Observable<void>;
  abstract end(): Observable<void>;
  abstract me(): Observable<DutyStatusDto>;
}
