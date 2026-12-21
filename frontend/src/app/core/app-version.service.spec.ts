import { TestBed } from '@angular/core/testing';
import { AppVersionService } from './app-version.service';

describe('AppVersionService', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('reads the version from /api/health', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue({ ok: true, json: async () => ({ status: 'ok', version: 'v1.0.0' }) }),
    );
    const service = TestBed.inject(AppVersionService);
    await vi.waitFor(() => expect(service.version()).toBe('v1.0.0'));
    expect(fetch).toHaveBeenCalledWith('/api/health');
  });

  it('stays empty when the request fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    const service = TestBed.inject(AppVersionService);
    await Promise.resolve();
    expect(service.version()).toBeNull();
  });
});
