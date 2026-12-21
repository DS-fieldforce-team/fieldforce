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
    // login + shell + 7 top-level feature pages + 3 nested customer-sites pages + 2 job-form pages = 14
    expect(lazy).toHaveLength(14);
    for (const route of lazy) {
      expect(await route.loadComponent!()).toBeTruthy();
    }
  });

  it('wraps every signed-in route in the shell as a child', () => {
    const shellRoute = routes.find((r) => r.path === '' && r.children);
    expect(shellRoute).toBeTruthy();
    const paths = shellRoute!.children!.map((c) => c.path);
    expect(paths).toContain('dashboard');
    expect(paths).toContain('customers');
    expect(paths).toContain('users');
    expect(paths).toContain('customers/:customerId/sites');
    expect(paths).toContain('customers/:customerId/sites/new');
    expect(paths).toContain('customers/:customerId/sites/:siteId/edit');
    expect(paths).toContain('jobs/new');
    expect(paths).toContain('jobs/:jobId/edit');
  });
});
