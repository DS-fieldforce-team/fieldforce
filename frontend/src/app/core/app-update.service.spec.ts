import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { SwUpdate, UnrecoverableStateEvent, VersionEvent } from '@angular/service-worker';
import { Subject } from 'rxjs';
import { AppUpdateService } from './app-update.service';

describe('AppUpdateService', () => {
  function setup(enabled: boolean) {
    const versionUpdates = new Subject<VersionEvent>();
    const unrecoverable = new Subject<UnrecoverableStateEvent>();
    const swUpdate = {
      isEnabled: enabled,
      versionUpdates,
      unrecoverable,
      activateUpdate: vi.fn().mockResolvedValue(true),
      checkForUpdate: vi.fn().mockResolvedValue(false),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: '**', children: [] }]),
        { provide: SwUpdate, useValue: swUpdate },
      ],
    });
    const service = TestBed.inject(AppUpdateService);
    const reload = vi
      .spyOn(service as unknown as { reload(): void }, 'reload')
      .mockImplementation(() => undefined);
    service.start();
    return { swUpdate, versionUpdates, unrecoverable, router: TestBed.inject(Router), reload };
  }

  it('does nothing when the service worker is off (development)', async () => {
    const { swUpdate, router, reload } = setup(false);
    await router.navigateByUrl('/a');
    expect(swUpdate.activateUpdate).not.toHaveBeenCalled();
    expect(reload).not.toHaveBeenCalled();
  });

  it('does not reload while no new version is ready', async () => {
    const { swUpdate, router, reload } = setup(true);
    await router.navigateByUrl('/a');
    expect(swUpdate.activateUpdate).not.toHaveBeenCalled();
    expect(reload).not.toHaveBeenCalled();
  });

  it('waits for the next screen change, then switches to the new version', async () => {
    const { swUpdate, versionUpdates, router, reload } = setup(true);
    versionUpdates.next({
      type: 'VERSION_READY',
      currentVersion: { hash: 'a' },
      latestVersion: { hash: 'b' },
    });
    expect(reload).not.toHaveBeenCalled(); // not in the middle of a form
    await router.navigateByUrl('/a');
    await Promise.resolve();
    expect(swUpdate.activateUpdate).toHaveBeenCalledOnce();
    expect(reload).toHaveBeenCalledOnce();
  });

  it('reloads when the service worker reports an unrecoverable state', () => {
    const { unrecoverable, reload } = setup(true);
    unrecoverable.next({ type: 'UNRECOVERABLE_STATE', reason: 'broken cache' });
    expect(reload).toHaveBeenCalledOnce();
  });
});
