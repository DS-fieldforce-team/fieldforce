import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { PhotoViewer } from './photo-viewer';

const PHOTOS = [
  { id: 1, url: '/api/files/1' },
  { id: 2, url: '/api/files/2' },
  { id: 3, url: '/api/files/3' },
];

function build(startIndex: number) {
  const ref = { close: vi.fn() } as unknown as MatDialogRef<PhotoViewer>;
  TestBed.configureTestingModule({
    providers: [
      { provide: MAT_DIALOG_DATA, useValue: { photos: PHOTOS, startIndex } },
      { provide: MatDialogRef, useValue: ref },
    ],
  });
  const fixture = TestBed.createComponent(PhotoViewer);
  fixture.detectChanges();
  return { fixture, ref };
}

describe('PhotoViewer', () => {
  it('navigates with the arrow keys and stops at the ends', () => {
    const { fixture } = build(0);
    const comp = fixture.componentInstance as unknown as {
      index: () => number;
      onKey: (e: KeyboardEvent) => void;
    };
    expect(comp.index()).toBe(0);
    comp.onKey(new KeyboardEvent('keydown', { key: 'ArrowLeft' }));
    expect(comp.index()).toBe(0); // guarded
    comp.onKey(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
    comp.onKey(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
    expect(comp.index()).toBe(2);
    comp.onKey(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
    expect(comp.index()).toBe(2); // clamped at the last photo
  });

  it('closes via the dialog ref', () => {
    const { fixture, ref } = build(1);
    const comp = fixture.componentInstance as unknown as { close: () => void };
    comp.close();
    expect(ref.close).toHaveBeenCalled();
  });
});
