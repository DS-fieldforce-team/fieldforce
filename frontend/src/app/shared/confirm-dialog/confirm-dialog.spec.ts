import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { MAT_DIALOG_DATA, MatDialogRef } from '@angular/material/dialog';
import { ConfirmDialog, ConfirmDialogData } from './confirm-dialog';

describe('ConfirmDialog', () => {
  const data: ConfirmDialogData = {
    title: 'Delete customer Nishat Mills?',
    message: 'The customer and its sites will be removed.',
    confirmLabel: 'Delete',
    danger: true,
  };
  let close: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    close = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        { provide: MAT_DIALOG_DATA, useValue: data },
        { provide: MatDialogRef, useValue: { close } },
      ],
    });
  });

  it('renders the title, body and real verb from data', () => {
    const fixture = TestBed.createComponent(ConfirmDialog);
    fixture.detectChanges();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain(data.title);
    expect(text).toContain(data.message);
    expect(text).toContain('Delete');
    expect(text).not.toContain('OK');
  });

  it('adds the danger class when danger is true', () => {
    const fixture = TestBed.createComponent(ConfirmDialog);
    fixture.detectChanges();
    expect(fixture.debugElement.query(By.css('.confirm__confirm--danger'))).toBeTruthy();
  });

  it('closes with true when the confirm button is clicked', () => {
    const fixture = TestBed.createComponent(ConfirmDialog);
    fixture.detectChanges();
    fixture.debugElement.query(By.css('.confirm__confirm')).nativeElement.click();
    expect(close).toHaveBeenCalledWith(true);
  });

  it('closes with false when the cancel button is clicked', () => {
    const fixture = TestBed.createComponent(ConfirmDialog);
    fixture.detectChanges();
    fixture.debugElement.query(By.css('.confirm__cancel')).nativeElement.click();
    expect(close).toHaveBeenCalledWith(false);
  });
});
