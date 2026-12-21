import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';
import { JobDto } from '../../core/api/models';
import { SnackbarService } from '../../shared';
import { Completion } from './field-api';
import { MyDayService } from './my-day.service';

const MAX_EDGE = 1600;
const MAX_PHOTOS = 5;

function encode(canvas: HTMLCanvasElement, type: string): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('Encoding failed'))),
      type,
      0.84,
    ),
  );
}

/** Scale the longest edge without enlarging small images. */
export function photoSize(width: number, height: number): [number, number] {
  const scale = Math.min(1, MAX_EDGE / Math.max(width, height));
  return [Math.max(1, Math.round(width * scale)), Math.max(1, Math.round(height * scale))];
}

async function compress(file: File): Promise<Blob> {
  if (!['image/jpeg', 'image/png'].includes(file.type)) throw new Error('Unsupported image');
  const bitmap = await createImageBitmap(file);
  try {
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = photoSize(bitmap.width, bitmap.height);
    canvas.getContext('2d')!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    return await encode(canvas, 'image/jpeg');
  } finally {
    bitmap.close();
  }
}

@Component({
  selector: 'app-job-report',
  templateUrl: './job-report.html',
  styleUrls: ['./job-detail.scss', './job-report.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class JobReport {
  readonly job = input.required<JobDto>();
  readonly back = output<void>();

  private readonly day = inject(MyDayService);
  private readonly toast = inject(SnackbarService);
  private readonly destroy = inject(DestroyRef);
  protected readonly photos = signal<{ blob: Blob; url: string }[]>([]);
  protected readonly signed = signal(false);
  protected readonly notes = signal('');
  protected readonly busy = signal(false);
  protected readonly limit = MAX_PHOTOS;
  protected pending?: Completion;

  constructor() {
    this.destroy.onDestroy(() => this.photos().forEach((photo) => URL.revokeObjectURL(photo.url)));
  }

  protected async add(input: HTMLInputElement): Promise<void> {
    const files = Array.from(input.files ?? []);
    input.value = '';
    if (this.photos().length + files.length > MAX_PHOTOS) {
      this.toast.error('Choose at most five photos.');
      return;
    }
    this.busy.set(true);
    try {
      for (const file of files) {
        const blob = await compress(file);
        if (this.destroy.destroyed) return;
        this.photos.update((list) => [...list, { blob, url: URL.createObjectURL(blob) }]);
      }
    } catch {
      this.toast.error('Choose a readable JPEG or PNG.');
    } finally {
      this.busy.set(false);
    }
  }

  protected remove(url: string): void {
    URL.revokeObjectURL(url);
    this.photos.update((list) => list.filter((p) => p.url !== url));
  }

  protected draw(canvas: HTMLCanvasElement, event: PointerEvent): void {
    if (this.busy() || this.pending || !event.isPrimary) return;
    const ctx = canvas.getContext('2d')!;
    const x = (event.offsetX * canvas.width) / canvas.clientWidth;
    const y = (event.offsetY * canvas.height) / canvas.clientHeight;
    if (event.type === 'pointerdown') {
      canvas.setPointerCapture(event.pointerId);
      ctx.beginPath();
      ctx.moveTo(x, y);
    } else if (canvas.hasPointerCapture(event.pointerId) && event.buttons) {
      ctx.lineWidth = 4;
      ctx.strokeStyle = getComputedStyle(canvas).color;
      ctx.lineTo(x, y);
      ctx.stroke();
      this.signed.set(true);
    }
  }

  protected clear(canvas: HTMLCanvasElement): void {
    canvas.getContext('2d')!.clearRect(0, 0, canvas.width, canvas.height);
    this.signed.set(false);
  }

  protected async submit(canvas: HTMLCanvasElement): Promise<void> {
    if (this.busy() || !this.notes().trim() || !this.signed() || !this.photos().length) return;
    this.busy.set(true);
    try {
      this.pending ??= {
        jobId: this.job().id,
        notes: this.notes().trim(),
        signature: await encode(canvas, 'image/png'),
        photos: this.photos().map((p) => p.blob),
        clientRequestId: crypto.randomUUID(),
        completionId: crypto.randomUUID(),
      };
      this.day.outbox
        .submit({
          jobId: this.job().id,
          title: this.job().title,
          kind: 'report',
          clientRequestId: this.pending.clientRequestId,
          report: this.pending,
        })
        .pipe(
          takeUntilDestroyed(this.destroy),
          finalize(() => this.busy.set(false)),
        )
        .subscribe({
          next: (sent) => {
            if (!sent) {
              this.back.emit();
              return;
            }
            this.toast.success('Report submitted and job completed.');
            this.day.load();
            this.back.emit();
          },
          error: () => this.toast.error('Could not complete the job. Retry this submission.'),
        });
    } catch {
      this.busy.set(false);
      this.toast.error('Cannot prepare report. Check your HTTPS connection.');
    }
  }
}
