import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  computed,
  inject,
  signal,
} from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { ReportPhotoDto } from '../../../../core/api/models';

export interface PhotoViewerData {
  photos: ReportPhotoDto[];
  startIndex: number;
}

/**
 * Full-size photo lightbox for the report images — opens from the detail page
 * and supports keyboard navigation (Left/Right, Escape). Reuses Material's
 * backdrop so it participates in focus trapping.
 */
@Component({
  selector: 'app-photo-viewer',
  imports: [MatDialogModule],
  templateUrl: './photo-viewer.html',
  styleUrl: './photo-viewer.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PhotoViewer {
  private readonly data = inject<PhotoViewerData>(MAT_DIALOG_DATA);
  private readonly ref = inject(MatDialogRef<PhotoViewer>);
  private readonly el = inject(ElementRef<HTMLElement>);

  protected readonly photos = this.data.photos;
  protected readonly index = signal(
    Math.min(Math.max(0, this.data.startIndex), Math.max(0, this.data.photos.length - 1)),
  );
  protected readonly current = computed(() => this.photos[this.index()] ?? null);
  protected readonly hasPrev = computed(() => this.index() > 0);
  protected readonly hasNext = computed(() => this.index() < this.photos.length - 1);

  protected prev(): void {
    if (this.hasPrev()) this.index.update((i) => i - 1);
  }

  protected next(): void {
    if (this.hasNext()) this.index.update((i) => i + 1);
  }

  protected close(): void {
    this.ref.close();
  }

  @HostListener('document:keydown', ['$event'])
  protected onKey(event: KeyboardEvent): void {
    if (event.key === 'ArrowLeft') {
      this.prev();
      event.preventDefault();
    } else if (event.key === 'ArrowRight') {
      this.next();
      event.preventDefault();
    }
    // Escape is handled by MatDialog itself.
    void this.el;
  }
}
