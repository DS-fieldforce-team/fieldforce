import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HttpSitesApi } from './http-sites.api';
import { SiteInput } from './sites.api';

const site: SiteInput = {
  customerId: 1,
  name: 'Nishat Mill 1',
  address: 'Lahore',
  latitude: 31.47,
  longitude: 74.41,
};

describe('HttpSitesApi', () => {
  let api: HttpSitesApi;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), HttpSitesApi],
    });
    api = TestBed.inject(HttpSitesApi);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('lists the sites of one customer', () => {
    api.list({ customerId: 1, page: 1, pageSize: 10 }).subscribe();
    const request = backend.expectOne((r) => r.url === '/api/sites');
    expect(request.request.params.get('customerId')).toBe('1');
    expect(request.request.params.has('search')).toBe(false);
    request.flush({ items: [], page: 1, pageSize: 10, totalCount: 0 });
  });

  it('gets, creates, updates and deletes a site', () => {
    api.getById(3).subscribe();
    api.create(site).subscribe();
    api.update(3, site).subscribe();
    api.remove(3).subscribe();
    backend.expectOne({ method: 'GET', url: '/api/sites/3' });
    expect(backend.expectOne({ method: 'POST', url: '/api/sites' }).request.body).toEqual(site);
    expect(backend.expectOne({ method: 'PUT', url: '/api/sites/3' }).request.body).toEqual(site);
    backend.expectOne({ method: 'DELETE', url: '/api/sites/3' });
  });
});
