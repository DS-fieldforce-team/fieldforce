import { Observable } from 'rxjs';
import { DashboardAttentionDto, DashboardSummaryDto } from './models';

/** /api/dashboard — docs/api-contract.md §Dashboard. Admin and Planner. */
export abstract class DashboardApi {
  abstract summary(date?: string): Observable<DashboardSummaryDto>;
  abstract attention(date?: string): Observable<DashboardAttentionDto>;
}
