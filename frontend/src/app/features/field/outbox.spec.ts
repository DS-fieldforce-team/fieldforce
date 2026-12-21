import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { firstValueFrom, of, throwError } from 'rxjs';
import { vi } from 'vitest';
import { AuthService } from '../../core/auth.service';
import { ConfirmDialogService, SnackbarService } from '../../shared';
import { FieldApi } from './field-api';
import { Outbox } from './outbox';
import { Item, OutboxStore, Work } from './outbox-store';

describe('Field outbox', () => {
  const work: Work = { kind: 'start', jobId: 8, title: 'Repair', clientRequestId: 'original' };
  function setup() {
    const saved = new Map<string, Item>();
    const action = vi.fn().mockReturnValue(of({}));
    const storage = {
      list: async () => [...saved.values()],
      put: async (owner: number, item: Item) => {
        expect(owner).toBe(7);
        saved.set(item.clientRequestId, item);
      },
      remove: async (owner: number, key: string) => saved.delete(key),
    };
    TestBed.configureTestingModule({
      providers: [
        Outbox,
        { provide: FieldApi, useValue: { action } },
        { provide: OutboxStore, useValue: storage },
        { provide: AuthService, useValue: { user: () => ({ id: 7 }) } },
        { provide: SnackbarService, useValue: { success: vi.fn(), error: vi.fn() } },
        { provide: ConfirmDialogService, useValue: { ask: async () => true } },
      ],
    });
    return { queue: TestBed.inject(Outbox), action, saved };
  }
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 11, 19));
  });
  afterEach(() => {
    vi.useRealTimers();
  });
  it('replays a network failure once with the original ID', async () => {
    const { queue, action, saved } = setup();
    action.mockReturnValueOnce(throwError(() => new HttpErrorResponse({ status: 0 })));
    expect(await firstValueFrom(queue.submit(work))).toBe(false);
    await Promise.all([queue.retry(true), queue.retry(true)]);
    expect(action).toHaveBeenCalledTimes(2);
    expect(action).toHaveBeenLastCalledWith(8, 'start', 'original', undefined);
    expect(saved.size).toBe(0);
  });
  it('keeps a rejected item until explicit dismissal', async () => {
    const { queue, action } = setup();
    action
      .mockReturnValueOnce(throwError(() => new HttpErrorResponse({ status: 0 })))
      .mockReturnValue(
        throwError(() => new HttpErrorResponse({ status: 409, error: { detail: 'Reassigned' } })),
      );
    await firstValueFrom(queue.submit(work));
    await queue.retry(true);
    await queue.retry(true);
    expect(action).toHaveBeenCalledTimes(2);
    expect(queue.items()[0].error).toBe('Reassigned');
    await queue.dismiss(queue.items()[0]);
    expect(queue.has(8)).toBe(false);
  });
  it('backs off and prevents a duplicate while waiting', async () => {
    const { queue, action } = setup();
    action.mockReturnValue(throwError(() => new HttpErrorResponse({ status: 503 })));
    await firstValueFrom(queue.submit(work));
    await queue.retry();
    await queue.retry();
    expect(action).toHaveBeenCalledTimes(2);
    await expect(firstValueFrom(queue.submit(work))).rejects.toThrow('Already pending');
  });
});
