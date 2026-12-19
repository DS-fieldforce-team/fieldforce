import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HttpCustomersApi } from './http-customers.api';
import { CustomerDto } from './models';

const nishat: CustomerDto = {
  id: 1,
  name: 'Nishat',
  contactName: 'Ahmed',
  phone: '+92 300 0000000',
  email: 'ahmed@nishat.test',
};

describe('HttpCustomersApi', () => {
  let api: HttpCustomersApi;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), HttpCustomersApi],
    });
    api = TestBed.inject(HttpCustomersApi);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('lists customers and leaves out an empty search', () => {
    api.list({ search: '', page: 1, pageSize: 10 }).subscribe();
    const request = backend.expectOne((r) => r.url === '/api/customers');
    expect(request.request.params.keys().sort()).toEqual(['page', 'pageSize']);
    request.flush({ items: [nishat], page: 1, pageSize: 10, totalCount: 1 });
  });

  it('gets, creates and updates a customer', () => {
    const input = {
      name: nishat.name,
      contactName: nishat.contactName,
      phone: nishat.phone,
      email: nishat.email,
    };
    api.getById(1).subscribe();
    api.create(input).subscribe();
    api.update(1, input).subscribe();
    expect(backend.expectOne({ method: 'GET', url: '/api/customers/1' })).toBeTruthy();
    expect(backend.expectOne({ method: 'POST', url: '/api/customers' }).request.body).toEqual(
      input,
    );
    expect(backend.expectOne({ method: 'PUT', url: '/api/customers/1' }).request.body).toEqual(
      input,
    );
  });

  it('passes a 409 IN_USE on delete to the caller', () => {
    let status: number | undefined;
    api.remove(1).subscribe({ error: (e) => (status = e.status) });
    const request = backend.expectOne('/api/customers/1');
    expect(request.request.method).toBe('DELETE');
    request.flush({ code: 'IN_USE' }, { status: 409, statusText: 'Conflict' });
    expect(status).toBe(409);
  });
});
