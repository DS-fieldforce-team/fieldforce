import { Routes } from '@angular/router';
import { guestGuard, OFFICE_ROLES, roleGuard } from './core/guards';

export const routes: Routes = [
  {
    path: 'login',
    canActivate: [guestGuard],
    title: 'Sign in · FieldForce',
    loadComponent: () => import('./features/auth/login').then((m) => m.Login),
  },
  {
    // Every signed-in route is rendered inside the app shell (top bar + role-aware sidebar).
    path: '',
    loadComponent: () => import('./features/shell/shell').then((m) => m.Shell),
    children: [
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
