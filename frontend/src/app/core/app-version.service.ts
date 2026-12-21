import { Injectable, signal } from '@angular/core';

/** The release the server is running (for example "v1.0.0"), read once from /api/health. */
@Injectable({ providedIn: 'root' })
export class AppVersionService {
  readonly version = signal<string | null>(null);

  constructor() {
    void this.load();
  }

  private async load(): Promise<void> {
    try {
      const response = await fetch('/api/health');
      if (!response.ok) return;
      const body = (await response.json()) as { version?: string };
      if (body.version) this.version.set(body.version);
    } catch {
      // The version is a nicety: the app works without it.
    }
  }
}
