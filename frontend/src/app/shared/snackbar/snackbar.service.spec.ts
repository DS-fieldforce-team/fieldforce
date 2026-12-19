import { TestBed } from '@angular/core/testing';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Subject } from 'rxjs';
import { SnackbarService } from './snackbar.service';

describe('SnackbarService', () => {
  let open: ReturnType<typeof vi.fn>;
  let service: SnackbarService;

  beforeEach(() => {
    open = vi.fn().mockReturnValue(stubRef());
    TestBed.configureTestingModule({
      providers: [{ provide: MatSnackBar, useValue: { open } }],
    });
    service = TestBed.inject(SnackbarService);
  });

  it('success uses the success panel class and the default 4 s duration', () => {
    service.success('Saved');
    expect(open).toHaveBeenCalledOnce();
    const [message, action, config] = open.mock.calls[0];
    expect(message).toBe('Saved');
    expect(action).toBeUndefined();
    expect(config.panelClass).toBe('ff-snackbar--success');
    expect(config.duration).toBe(4000);
    expect(config.verticalPosition).toBe('bottom');
    expect(config.horizontalPosition).toBe('center');
  });

  it('error stays longer (6 s) and uses the error panel class', () => {
    service.error('Nope');
    const [, , config] = open.mock.calls[0];
    expect(config.panelClass).toBe('ff-snackbar--error');
    expect(config.duration).toBe(6000);
  });

  it('undoable resolves true when the user clicks Undo before dismissal', async () => {
    const action$ = new Subject<void>();
    const dismissed$ = new Subject<void>();
    open.mockReturnValue({
      onAction: () => action$.asObservable(),
      afterDismissed: () => dismissed$.asObservable(),
    });
    const pending = service.undoable('Assigned to Usman');
    action$.next();
    dismissed$.next();
    dismissed$.complete();
    await expect(pending).resolves.toBe(true);
    expect(open.mock.calls[0][1]).toBe('Undo');
  });

  it('undoable resolves false when the user does nothing', async () => {
    const action$ = new Subject<void>();
    const dismissed$ = new Subject<void>();
    open.mockReturnValue({
      onAction: () => action$.asObservable(),
      afterDismissed: () => dismissed$.asObservable(),
    });
    const pending = service.undoable('Assigned to Usman');
    dismissed$.next();
    dismissed$.complete();
    await expect(pending).resolves.toBe(false);
  });
});

function stubRef() {
  return {
    onAction: () => new Subject<void>().asObservable(),
    afterDismissed: () => new Subject<void>().asObservable(),
  };
}
