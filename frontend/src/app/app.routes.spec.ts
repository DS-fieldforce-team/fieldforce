import { Route } from '@angular/router';
import { routes } from './app.routes';

function allWithLoadComponent(all: Route[]): Route[] {
  const result: Route[] = [];
  for (const route of all) {
    if (route.loadComponent) result.push(route);
    if (route.children) result.push(...allWithLoadComponent(route.children));
  }
  return result;
}

describe('routes', () => {
  it('lazy-loads every feature page and the shell that hosts them', async () => {
    const lazy = allWithLoadComponent(routes);
    // 7 feature pages (dashboard, schedule, jobs, map, customers, users, field/today) + login + shell
    expect(lazy).toHaveLength(9);
    for (const route of lazy) {
      expect(await route.loadComponent!()).toBeTruthy();
    }
  });

  it('wraps every signed-in route in the shell as a child', () => {
    const shellRoute = routes.find((r) => r.path === '' && r.children);
    expect(shellRoute).toBeTruthy();
    expect(shellRoute!.children!.length).toBe(7);
    const paths = shellRoute!.children!.map((c) => c.path);
    expect(paths).toEqual([
      'dashboard',
      'schedule',
      'jobs',
      'map',
      'customers',
      'users',
      'field/today',
    ]);
  });
});
