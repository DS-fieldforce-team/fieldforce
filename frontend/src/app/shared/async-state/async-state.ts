import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';

export type AsyncStateValue = 'loading' | 'empty' | 'error' | 'ready';

/** Milliseconds before the loading view adds "Still loading…" — see ui-design-system §5.3. */
const LONG_LOAD_MS = 10_000;

/**
 * Wrap every data area so loading/empty/error states look the same across the
 * app — see docs/specification.md §7.3 and docs/ui-design-system.md §5.3.
 * Default content slot is shown when state is 'ready'; an [empty-action]
 * attribute slot lets the empty state show a page-specific call to action.
 */
@Component({
  selector: 'app-async-state',
  templateUrl: './async-state.html',
  styleUrl: './async-state.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AsyncState {
  readonly state = input.required<AsyncStateValue>();
  readonly emptyMessage = input('No results yet.');
  readonly errorMessage = input('Something went wrong.');
  readonly correlationId = input<string | null>(null);
  readonly retry = output<void>();

  protected readonly longLoad = signal(false);
  private timer: ReturnType<typeof setTimeout> | null = null;

  constructor() {
    const destroyRef = inject(DestroyRef);
    effect(() => {
      // Restart the long-load timer each time the loading state is entered.
      this.clearTimer();
      this.longLoad.set(false);
      if (this.state() === 'loading') {
        this.timer = setTimeout(() => this.longLoad.set(true), LONG_LOAD_MS);
      }
    });
    destroyRef.onDestroy(() => this.clearTimer());
  }

  protected onRetry(): void {
    this.retry.emit();
  }

  private clearTimer(): void {
    if (this.timer !== null) {
      clearTimeout(this.timer);
      this.timer = null;
    }
  }
}
