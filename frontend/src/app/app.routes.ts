import { Routes } from '@angular/router';
import { guestGuard, homeGuard, OFFICE_ROLES, roleGuard, signedInGuard } from './core/guards';

export const routes: Routes = [
  {
    path: 'login',
    canActivate: [guestGuard],
    title: 'Sign in · FieldForce',
    loadComponent: () => import('./features/auth/login').then((m) => m.Login),
  },
  {
    path: 'change-password',
    canActivate: [signedInGuard],
    title: 'Change password · FieldForce',
    loadComponent: () => import('./features/auth/change-password').then((m) => m.ChangePassword),
  },
  {
    // Every signed-in route is rendered inside the app shell (top bar + role-aware sidebar).
    path: '',
    loadComponent: () => import('./features/shell/shell').then((m) => m.Shell),
    children: [
      // Without this the bare address shows the shell around an empty page.
      { path: '', pathMatch: 'full', canActivate: [homeGuard], children: [] },
      {
        path: 'dashboard',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Dashboard · FieldForce',
        loadComponent: () => import('./features/dashboard/dashboard').then((m) => m.Dashboard),
      },
      {
        path: 'schedule',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Schedule · FieldForce',
        loadComponent: () => import('./features/schedule/schedule').then((m) => m.Schedule),
      },
      {
        path: 'jobs',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Jobs · FieldForce',
        loadComponent: () => import('./features/jobs/jobs').then((m) => m.Jobs),
      },
      {
        path: 'jobs/new',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'New job · FieldForce',
        loadComponent: () => import('./features/jobs/form/job-form').then((m) => m.JobForm),
      },
      {
        path: 'jobs/:jobId/edit',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Edit job · FieldForce',
        loadComponent: () => import('./features/jobs/form/job-form').then((m) => m.JobForm),
      },
      {
        path: 'jobs/:jobId',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Job · FieldForce',
        loadComponent: () => import('./features/jobs/detail/job-detail').then((m) => m.JobDetail),
      },
      {
        path: 'map',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Live map · FieldForce',
        loadComponent: () => import('./features/map/live-map').then((m) => m.LiveMap),
      },
      {
        path: 'customers',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Customers and sites · FieldForce',
        loadComponent: () => import('./features/customers/customers').then((m) => m.Customers),
      },
      {
        path: 'customers/:customerId/sites',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Sites · FieldForce',
        loadComponent: () =>
          import('./features/customers/sites/sites-list').then((m) => m.SitesList),
      },
      {
        path: 'customers/:customerId/sites/new',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'New site · FieldForce',
        loadComponent: () => import('./features/customers/sites/site-form').then((m) => m.SiteForm),
      },
      {
        path: 'customers/:customerId/sites/:siteId/edit',
        canActivate: [roleGuard(...OFFICE_ROLES)],
        title: 'Edit site · FieldForce',
        loadComponent: () => import('./features/customers/sites/site-form').then((m) => m.SiteForm),
      },
      {
        path: 'users',
        canActivate: [roleGuard('Admin')],
        title: 'Users · FieldForce',
        loadComponent: () => import('./features/users/users').then((m) => m.Users),
      },
      {
        path: 'field/today',
        canActivate: [roleGuard('FieldStaff')],
        title: 'My day · FieldForce',
        loadComponent: () => import('./features/field/my-day').then((m) => m.MyDay),
      },
    ],
  },
  { path: '**', redirectTo: 'login' },
];
