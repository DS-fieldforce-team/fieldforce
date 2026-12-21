import { ChangeDetectionStrategy, Component, Injectable, inject, signal } from '@angular/core';
import {
  MAT_DIALOG_DATA,
  MatDialog,
  MatDialogModule,
  MatDialogRef,
} from '@angular/material/dialog';
import { firstValueFrom } from 'rxjs';
import { UserRef } from '../../../../core/api/models';

export interface AssignDialogData {
  title: string;
  staff: UserRef[];
  currentAssigneeId: number | null;
  confirmLabel: string;
}

/**
 * Pick a field-staff member to assign (or reassign) a job to. Returns the
 * selected staff id, or null when the user cancels.
 */
@Component({
  selector: 'app-assign-dialog',
  imports: [MatDialogModule],
  templateUrl: './assign-dialog.html',
  styleUrl: './assign-dialog.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AssignDialog {
  protected readonly data = inject<AssignDialogData>(MAT_DIALOG_DATA);
  private readonly ref = inject(MatDialogRef<AssignDialog, number | null>);

  protected readonly selected = signal<number | null>(this.data.currentAssigneeId);

  protected onSelect(value: string): void {
    this.selected.set(value ? Number(value) : null);
  }

  protected confirm(): void {
    const id = this.selected();
    if (id === null) return;
    this.ref.close(id);
  }

  protected cancel(): void {
    this.ref.close(null);
  }
}

@Injectable({ providedIn: 'root' })
export class AssignDialogService {
  private readonly dialog = inject(MatDialog);

  async pick(data: AssignDialogData): Promise<number | null> {
    const ref = this.dialog.open<AssignDialog, AssignDialogData, number | null>(AssignDialog, {
      data,
      autoFocus: 'dialog',
      restoreFocus: true,
      width: '420px',
    });
    const result = await firstValueFrom(ref.afterClosed());
    return result ?? null;
  }
}
