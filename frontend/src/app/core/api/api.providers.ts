import { EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { CustomersApi } from './customers.api';
import { DashboardApi } from './dashboard.api';
import { DutyApi } from './duty.api';
import { JobsApi } from './jobs.api';
import { LocationsApi } from './locations.api';
import { MockCustomersApi } from './mock/mock-customers.api';
import { MockDashboardApi } from './mock/mock-dashboard.api';
import { MockDutyApi } from './mock/mock-duty.api';
import { MockJobsApi } from './mock/mock-jobs.api';
import { MockLocationsApi } from './mock/mock-locations.api';
import { MockReportsApi } from './mock/mock-reports.api';
import { MockSitesApi } from './mock/mock-sites.api';
import { MockUsersApi } from './mock/mock-users.api';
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
    { provide: UsersApi, useClass: MockUsersApi },
    { provide: CustomersApi, useClass: MockCustomersApi },
    { provide: SitesApi, useClass: MockSitesApi },
    { provide: JobsApi, useClass: MockJobsApi },
    { provide: ReportsApi, useClass: MockReportsApi },
    { provide: DutyApi, useClass: MockDutyApi },
    { provide: LocationsApi, useClass: MockLocationsApi },
    { provide: DashboardApi, useClass: MockDashboardApi },
  ]);
}
