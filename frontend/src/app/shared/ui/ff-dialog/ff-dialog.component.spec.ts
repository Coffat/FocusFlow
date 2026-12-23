import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';
import { FfDialogComponent, FfDialogSize } from './ff-dialog.component';

@Component({
  standalone: true,
  imports: [FfDialogComponent],
  template: `
    <ff-dialog
      [visible]="visible()"
      [size]="size()"
      [eyebrow]="eyebrow()"
      [title]="title()"
      [subtitle]="subtitle()"
      [showCloseButton]="showCloseButton()"
      [dismissableMask]="dismissableMask()"
      [closeOnEscape]="closeOnEscape()"
      dialogTestId="test-ff-dialog"
      (closeRequested)="closeCount.set(closeCount() + 1)"
    >
      <div ffDialogHeaderMeta data-testid="projected-meta">Meta Pill</div>
      <p data-testid="projected-body">Nội dung hộp thoại</p>
      <div ffDialogFooter data-testid="projected-footer">
        <button type="button">Lưu</button>
      </div>
    </ff-dialog>
  `,
})
class TestDialogHostComponent {
  readonly visible = signal<boolean>(true);
  readonly size = signal<FfDialogSize>('md');
  readonly eyebrow = signal<string | null>('Phiên học');
  readonly title = signal<string>('Tiêu đề kiểm thử');
  readonly subtitle = signal<string | null>('Mô tả ngắn gọn');
  readonly showCloseButton = signal<boolean>(true);
  readonly dismissableMask = signal<boolean>(true);
  readonly closeOnEscape = signal<boolean>(true);
  readonly closeCount = signal<number>(0);
}

describe('FfDialogComponent', () => {
  let fixture: ComponentFixture<TestDialogHostComponent>;
  let host: TestDialogHostComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [TestDialogHostComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(TestDialogHostComponent);
    host = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('hiển thị đầy đủ header, headerMeta, body, footer và class kích thước tương ứng', () => {
    const el = fixture.nativeElement as HTMLElement;
    const dialog = el.querySelector('[data-testid="test-ff-dialog"]') as HTMLElement;
    expect(dialog).toBeTruthy();
    expect(dialog.classList.contains('ff-dialog')).toBe(true);
    expect(dialog.classList.contains('ff-dialog--md')).toBe(true);

    expect(el.textContent).toContain('Phiên học');
    expect(el.textContent).toContain('Tiêu đề kiểm thử');
    expect(el.textContent).toContain('Mô tả ngắn gọn');
    expect(el.querySelector('[data-testid="projected-meta"]')?.textContent).toContain('Meta Pill');
    expect(el.querySelector('[data-testid="projected-body"]')?.textContent).toContain(
      'Nội dung hộp thoại'
    );
    expect(el.querySelector('[data-testid="projected-footer"]')?.textContent).toContain('Lưu');

    host.size.set('lg');
    fixture.detectChanges();
    expect(dialog.classList.contains('ff-dialog--lg')).toBe(true);
  });

  it('phát closeRequested khi bấm nút đóng và khi nhấn Escape', () => {
    const el = fixture.nativeElement as HTMLElement;
    const closeBtn = el.querySelector('[data-testid="ff-dialog-close-btn"]') as HTMLButtonElement;
    expect(closeBtn).toBeTruthy();

    closeBtn.click();
    expect(host.closeCount()).toBe(1);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(host.closeCount()).toBe(2);

    host.closeOnEscape.set(false);
    fixture.detectChanges();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(host.closeCount()).toBe(2);
  });

  it('không chặn Escape khi có global-confirm-dialog đang mở phía trên', () => {
    const fakeConfirm = document.createElement('section');
    fakeConfirm.setAttribute('data-testid', 'global-confirm-dialog');
    document.body.appendChild(fakeConfirm);
    try {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
      expect(host.closeCount()).toBe(0);
    } finally {
      fakeConfirm.remove();
    }
  });

  it('phát closeRequested khi bấm vào mask backdrop nếu dismissableMask = true', () => {
    const el = fixture.nativeElement as HTMLElement;
    const mask = el.querySelector('.ff-dialog-mask') as HTMLElement;
    expect(mask).toBeTruthy();

    mask.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    expect(host.closeCount()).toBe(1);

    host.dismissableMask.set(false);
    fixture.detectChanges();
    mask.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    expect(host.closeCount()).toBe(1);
  });

  it('gắn role="dialog", aria-modal="true" và aria-labelledby khớp với tiêu đề h2', () => {
    const el = fixture.nativeElement as HTMLElement;
    const dialog = el.querySelector('[data-testid="test-ff-dialog"]') as HTMLElement;
    const heading = el.querySelector('h2') as HTMLElement;

    expect(dialog.getAttribute('role')).toBe('dialog');
    expect(dialog.getAttribute('aria-modal')).toBe('true');
    expect(heading.id).toBeTruthy();
    expect(dialog.getAttribute('aria-labelledby')).toBe(heading.id);

    host.title.set('');
    fixture.detectChanges();
    expect(dialog.getAttribute('aria-labelledby')).toBeNull();
  });

  it('tự động chuyển focus vào hộp thoại khi mở và trả focus về phần tử cũ khi đóng', async () => {
    const triggerBtn = document.createElement('button');
    triggerBtn.textContent = 'Mở hộp thoại';
    document.body.appendChild(triggerBtn);
    try {
      host.visible.set(false);
      fixture.detectChanges();

      triggerBtn.focus();
      expect(document.activeElement).toBe(triggerBtn);

      host.visible.set(true);
      fixture.detectChanges();
      await Promise.resolve();

      const el = fixture.nativeElement as HTMLElement;
      const shell = el.querySelector('.ff-dialog-shell') as HTMLElement;
      expect(shell.contains(document.activeElement)).toBe(true);

      host.visible.set(false);
      fixture.detectChanges();
      expect(document.activeElement).toBe(triggerBtn);
    } finally {
      triggerBtn.remove();
    }
  });

  it('không chặn Escape khi có consent-required-dialog đang mở phía trên', () => {
    const fakeConsent = document.createElement('div');
    fakeConsent.setAttribute('data-testid', 'consent-required-dialog');
    document.body.appendChild(fakeConsent);
    try {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
      expect(host.closeCount()).toBe(0);
    } finally {
      fakeConsent.remove();
    }
  });
});
