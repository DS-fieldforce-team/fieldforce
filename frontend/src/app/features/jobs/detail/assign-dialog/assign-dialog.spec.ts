import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { AssignDialog } from './assign-dialog';

const STAFF = [
  { id: 7, fullName: 'Usman Ali' },
  { id: 8, fullName: 'Hira Khan' },
];

function build(currentId: number | null) {
  const ref = { close: vi.fn() } as unknown as MatDialogRef<AssignDialog, number | null>;
  TestBed.configureTestingModule({
    providers: [
      {
        provide: MAT_DIALOG_DATA,
        useValue: {
          title: 'Assign job',
          staff: STAFF,
          currentAssigneeId: currentId,
          confirmLabel: 'Assign',
        },
      },
      { provide: MatDialogRef, useValue: ref },
    ],
  });
  const fixture = TestBed.createComponent(AssignDialog);
  fixture.detectChanges();
  return { fixture, ref };
}

describe('AssignDialog', () => {
  it('closes with the selected id when confirmed', () => {
    const { fixture, ref } = build(null);
    const comp = fixture.componentInstance as unknown as {
      onSelect: (v: string) => void;
      confirm: () => void;
    };
    comp.onSelect('8');
    comp.confirm();
    expect(ref.close).toHaveBeenCalledWith(8);
  });

  it('closes with null when cancelled', () => {
    const { fixture, ref } = build(7);
    const comp = fixture.componentInstance as unknown as { cancel: () => void };
    comp.cancel();
    expect(ref.close).toHaveBeenCalledWith(null);
  });

  it('refuses to confirm without a pick', () => {
    const { fixture, ref } = build(null);
    const comp = fixture.componentInstance as unknown as { confirm: () => void };
    comp.confirm();
    expect(ref.close).not.toHaveBeenCalled();
  });
});
