import { routes } from './app.routes';

describe('routes', () => {
  it('lazy-loads a page for every feature', async () => {
    const pages = routes.filter((route) => route.loadComponent);
    expect(pages).toHaveLength(8);
    for (const page of pages) {
      expect(await page.loadComponent!()).toBeTruthy();
    }
  });
});
