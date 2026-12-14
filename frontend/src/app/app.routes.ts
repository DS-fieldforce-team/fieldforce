import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'login',
    title: 'Sign in · FieldForce',
    loadComponent: () => import('./features/auth/login').then((m) => m.Login),
  },
  {
    path: 'dashboard',
    title: 'Dashboard · FieldForce',
    loadComponent: () => import('./features/dashboard/dashboard').then((m) => m.Dashboard),
  },
  {
    path: 'schedule',
    title: 'Schedule · FieldForce',
    loadComponent: () => import('./features/schedule/schedule').then((m) => m.Schedule),
  },
  {
    path: 'jobs',
    title: 'Jobs · FieldForce',
    loadComponent: () => import('./features/jobs/jobs').then((m) => m.Jobs),
  },
  {
    path: 'map',
    title: 'Live map · FieldForce',
    loadComponent: () => import('./features/map/live-map').then((m) => m.LiveMap),
  },
  {
    path: 'customers',
    title: 'Customers and sites · FieldForce',
    loadComponent: () => import('./features/customers/customers').then((m) => m.Customers),
  },
  {
    path: 'users',
    title: 'Users · FieldForce',
    loadComponent: () => import('./features/users/users').then((m) => m.Users),
  },
  {
    path: 'field/today',
    title: 'My day · FieldForce',
    loadComponent: () => import('./features/field/my-day').then((m) => m.MyDay),
  },
  { path: '**', redirectTo: 'login' },
];
