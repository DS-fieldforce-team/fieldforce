import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Login } from './login';

describe('Login', () => {
  async function render(status: number, body: object) {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(Login);
    TestBed.tick();
    TestBed.inject(HttpTestingController)
      .expectOne('/api/auth/me')
      .flush(body, { status, statusText: 'x' });
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows the user the API read from the database', async () => {
    const page = await render(200, { id: 2, fullName: 'Sana Planner', role: 'Planner' });
    expect(page.textContent).toContain('Sana Planner (Planner)');
  });

  it('treats 401 as connected but not signed in', async () => {
    const page = await render(401, {});
    expect(page.textContent).toContain('not signed in');
  });

  it('offers a retry when the server fails', async () => {
    const page = await render(500, {});
    expect(page.textContent).toContain('Retry');
  });
});
