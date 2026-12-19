import { Injectable, inject } from '@angular/core';
import {
  MatSnackBar,
  MatSnackBarConfig,
  MatSnackBarRef,
  TextOnlySnackBar,
} from '@angular/material/snack-bar';
import { firstValueFrom } from 'rxjs';

const DEFAULT_CONFIG: MatSnackBarConfig = {
  duration: 4000,
  horizontalPosition: 'center',
  verticalPosition: 'bottom',
};

/** One place to raise snackbars so screens don't style them by hand (ui-design-system §5.5). */
@Injectable({ providedIn: 'root' })
export class SnackbarService {
  private readonly bar = inject(MatSnackBar);

  success(message: string): MatSnackBarRef<TextOnlySnackBar> {
    return this.bar.open(message, undefined, {
      ...DEFAULT_CONFIG,
      panelClass: 'ff-snackbar--success',
    });
  }

  error(message: string): MatSnackBarRef<TextOnlySnackBar> {
    return this.bar.open(message, undefined, {
      ...DEFAULT_CONFIG,
      duration: 6000,
      panelClass: 'ff-snackbar--error',
    });
  }

  /**
   * Snackbar with an Undo button; resolves to true if the user clicked Undo
   * before it dismissed, false otherwise. Caller does the undo work itself.
   */
  async undoable(message: string): Promise<boolean> {
    const ref = this.bar.open(message, 'Undo', {
      ...DEFAULT_CONFIG,
      panelClass: 'ff-snackbar--undoable',
    });
    let undone = false;
    ref.onAction().subscribe(() => {
      undone = true;
    });
    await firstValueFrom(ref.afterDismissed());
    return undone;
  }
}
