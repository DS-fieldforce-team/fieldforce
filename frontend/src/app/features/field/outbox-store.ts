import { Injectable } from '@angular/core';
import { Completion } from './field-api';

export interface Work {
  jobId: number;
  clientRequestId: string;
  title: string;
  kind: 'start' | 'fail' | 'report';
  reason?: string;
  report?: Completion;
}

export interface Item extends Work {
  attempts: number;
  saved: number;
  next: number;
  error?: string;
}

const STORE = 'pending';

/** Keep blobs in IndexedDB and separate each signed-in worker's queue. */
@Injectable({ providedIn: 'root' })
export class OutboxStore {
  async list(owner: number): Promise<Item[]> {
    return this.run(owner, (store) => store.getAll());
  }
  async put(owner: number, item: Item): Promise<void> {
    await this.run(owner, (store) => store.put(item));
  }
  async remove(owner: number, key: string): Promise<void> {
    await this.run(owner, (store) => store.delete(key));
  }
  private async run<T>(owner: number, action: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
    const database = await new Promise<IDBDatabase>((resolve, reject) => {
      const open = indexedDB.open('fieldforce-outbox-' + owner, 1);
      open.onupgradeneeded = () =>
        open.result.createObjectStore(STORE, { keyPath: 'clientRequestId' });
      open.onerror = () => reject(open.error);
      open.onsuccess = () => resolve(open.result);
    });
    try {
      return await new Promise<T>((resolve, reject) => {
        const transaction = database.transaction(STORE, 'readwrite');
        const request = action(transaction.objectStore(STORE));
        transaction.oncomplete = () => resolve(request.result);
        transaction.onabort = () => reject(transaction.error);
      });
    } finally {
      database.close();
    }
  }
}
