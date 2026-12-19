import { HttpErrorResponse } from '@angular/common/http';
import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Observable,
  Subject,
  catchError,
  firstValueFrom,
  from,
  fromEvent,
  interval,
  map,
  throwError,
} from 'rxjs';
import { AuthService } from '../../core/auth.service';
import { ConfirmDialogService, SnackbarService } from '../../shared';
import { FieldApi } from './field-api';
import { Item, OutboxStore, Work } from './outbox-store';

const RETRY_MS = 30000;
const MAX_EXPONENT = 5;

@Injectable()
export class Outbox {
  private readonly api = inject(FieldApi);
  private readonly storage = inject(OutboxStore);
  private readonly user = inject(AuthService).user;
  private readonly owner = this.user()!.id;
  private readonly toast = inject(SnackbarService);
  private readonly confirm = inject(ConfirmDialogService);
  private readonly destroy = inject(DestroyRef);
  readonly items = signal<Item[]>([]);
  readonly sending = signal(false);
  readonly sent = new Subject<void>();

  constructor() {
    fromEvent(window, 'online')
      .pipe(takeUntilDestroyed())
      .subscribe(() => void this.retry(true));
    interval(RETRY_MS)
      .pipe(takeUntilDestroyed())
      .subscribe(() => void this.retry());
    void this.retry();
  }

  /** A job can have one outstanding action at a time. */
  has(jobId: number): boolean {
    return this.items().some((item) => item.jobId === jobId);
  }

  /** True means the server received the change, false means it is safely queued. */
  submit(work: Work): Observable<boolean> {
    if (this.has(work.jobId)) return throwError(() => new Error('Already pending'));
    if (!navigator.onLine) return from(this.enqueue(work));
    return this.send(work).pipe(
      map(() => true),
      catchError((error: unknown) => {
        if (error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500))
          return from(this.enqueue(work));
        return throwError(() => error);
      }),
    );
  }

  private async enqueue(work: Work): Promise<boolean> {
    const now = Date.now();
    const item = { ...work, saved: now, next: now, attempts: 0 };
    await this.storage.put(this.owner, item);
    this.items.update((list) => [...list, item]);
    this.toast.success('Saved on this device. Will retry automatically.');
    return false;
  }

  private send(work: Work): Observable<unknown> {
    if (work.kind === 'report') return this.api.finish(work.report!);
    return this.api.action(work.jobId, work.kind, work.clientRequestId, work.reason);
  }

  /** Reuse original request IDs even when only completion needs another attempt. */
  async retry(force = false): Promise<void> {
    if (this.sending()) return;
    this.sending.set(true);
    try {
      const list = await this.storage.list(this.owner);
      this.items.set(list);
      for (const item of list) {
        if (!navigator.onLine || this.destroy.destroyed || this.user()?.id !== this.owner) break;
        if (item.error || (!force && item.next > Date.now())) continue;
        await this.replay(item);
      }
    } catch {
      this.toast.error('Cannot access pending uploads on this device.');
    } finally {
      this.sending.set(false);
    }
  }

  private async replay(item: Item): Promise<void> {
    try {
      await firstValueFrom(this.send(item).pipe(takeUntilDestroyed(this.destroy)));
    } catch (error) {
      if (this.destroy.destroyed) return;
      const failed = {
        ...item,
        attempts: item.attempts + 1,
        next: Date.now() + RETRY_MS * 2 ** Math.min(item.attempts, MAX_EXPONENT),
      };
      if (
        error instanceof HttpErrorResponse &&
        error.status >= 400 &&
        error.status < 500 &&
        ![401, 408, 429].includes(error.status)
      ) {
        failed.error = error.error?.detail || 'The server rejected this change.';
      }
      await this.storage.put(this.owner, failed);
      this.items.update((list) =>
        list.map((row) => (row.clientRequestId === item.clientRequestId ? failed : row)),
      );
      return;
    }
    await this.remove(item);
    this.sent.next();
  }

  /** Keep rejected items until the worker explicitly dismisses them. */
  async dismiss(item: Item): Promise<void> {
    if (
      !item.error ||
      !(await this.confirm.ask({
        title: 'Discard saved change?',
        message: item.title,
        confirmLabel: 'Discard',
        danger: true,
      }))
    )
      return;
    try {
      await this.remove(item);
    } catch {
      this.toast.error('Could not remove saved change.');
    }
  }
  private async remove(item: Item): Promise<void> {
    await this.storage.remove(this.owner, item.clientRequestId);
    this.items.update((list) => list.filter((row) => row.clientRequestId !== item.clientRequestId));
  }
}
