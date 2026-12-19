import { EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { CustomersApi } from './customers.api';
import { DashboardApi } from './dashboard.api';
import { DutyApi } from './duty.api';
import { HttpCustomersApi } from './http-customers.api';
import { HttpJobsApi } from './http-jobs.api';
import { HttpLocationsApi } from './http-locations.api';
import { HttpSitesApi } from './http-sites.api';
import { HttpUsersApi } from './http-users.api';
import { JobsApi } from './jobs.api';
import { LocationsApi } from './locations.api';
import { MockDashboardApi } from './mock/mock-dashboard.api';
import { MockDutyApi } from './mock/mock-duty.api';
import { MockReportsApi } from './mock/mock-reports.api';
import { ReportsApi } from './reports.api';
import { SitesApi } from './sites.api';
import { UsersApi } from './users.api';

/**
 * Register one implementation per API group. A feature owner who finishes
 * their real HttpClient service swaps `useClass: MockXxxApi` for
 * `useClass: HttpXxxApi` on the line below it — one line per route.
 *
 * At release every line here points at a real service and the mocks are
 * deleted (issue #30 acceptance 3).
 */
export function provideApis(): EnvironmentProviders {
  return makeEnvironmentProviders([
    { provide: UsersApi, useClass: HttpUsersApi },
    { provide: CustomersApi, useClass: HttpCustomersApi },
    { provide: SitesApi, useClass: HttpSitesApi },
    { provide: JobsApi, useClass: HttpJobsApi },
    // Reports, duty and the dashboard are not injected anywhere: their screens call the API
    // directly (features/field/field-api.ts, features/dashboard/dashboard.service.ts).
    { provide: ReportsApi, useClass: MockReportsApi },
    { provide: DutyApi, useClass: MockDutyApi },
    { provide: LocationsApi, useClass: HttpLocationsApi },
    { provide: DashboardApi, useClass: MockDashboardApi },
  ]);
}
