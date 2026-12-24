import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { provideHttpClient } from '@angular/common/http';
import { ConfirmationService, MessageService } from 'primeng/api';
import { AppPopupService } from './core/services/app-popup.service';
import { App } from './app';

describe('App', () => {
  let fixture: ComponentFixture<App>;
  let messageService: MessageService;
  let confirmationService: ConfirmationService;
  let appPopupService: AppPopupService;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideNoopAnimations(),
        MessageService,
        ConfirmationService,
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(App);
    messageService = TestBed.inject(MessageService);
    confirmationService = TestBed.inject(ConfirmationService);
    appPopupService = TestBed.inject(AppPopupService);
    fixture.detectChanges();
  });

  it('khởi tạo App root thành công', () => {
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('mount đầy đủ ff-offline-banner, ff-system-popup, ff-consent-required-dialog, p-toast, p-confirmdialog và router-outlet ở root', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('ff-offline-banner')).toBeTruthy();
    expect(el.querySelector('ff-system-popup')).toBeTruthy();
    expect(el.querySelector('ff-consent-required-dialog')).toBeTruthy();
    expect(el.querySelector('p-toast')).toBeTruthy();
    expect(el.querySelector('p-confirmdialog')).toBeTruthy();
    expect(el.querySelector('router-outlet')).toBeTruthy();
  });

  it('hiển thị custom headless toast kèm nút sao chép mã tra cứu và nút đóng', () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    });

    messageService.add({
      severity: 'error',
      summary: 'Máy chủ gặp sự cố',
      detail: 'Vui lòng thử lại sau ít phút.',
      sticky: true,
      data: { correlationId: 'corr-abc-123' },
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="global-toast-card"]')?.getAttribute('data-severity')).toBe(
      'error',
    );
    expect(el.querySelector('[data-testid="global-toast-summary"]')?.textContent?.trim()).toBe(
      'Máy chủ gặp sự cố',
    );
    expect(el.querySelector('[data-testid="global-toast-detail"]')?.textContent?.trim()).toBe(
      'Vui lòng thử lại sau ít phút.',
    );

    const copyBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="global-toast-copy-correlation-btn"]',
    );
    expect(copyBtn?.textContent).toContain('Mã hỗ trợ:');
    expect(copyBtn?.textContent).toContain('corr-abc-123');
    expect(copyBtn?.textContent).toContain('Sao chép');
    expect(fixture.componentInstance.getToastIcon('error')).toBe('circle-x');
    expect(fixture.componentInstance.getToastIcon('warn')).toBe('alert-triangle');
    expect(fixture.componentInstance.getToastIcon('success')).toBe('check-circle-2');
    expect(fixture.componentInstance.getToastIcon('info')).toBe('info');
    copyBtn?.click();
    fixture.detectChanges();

    expect(writeText).toHaveBeenCalledWith('corr-abc-123');
    expect(el.querySelector('[data-testid="global-toast-copy-feedback"]')?.textContent?.trim()).toBe(
      'Đã sao chép',
    );

    const closeBtn = el.querySelector<HTMLButtonElement>('[data-testid="global-toast-close-btn"]');
    expect(closeBtn?.getAttribute('aria-label')).toBe('Đóng thông báo');
  });

  it('hiển thị custom headless ConfirmDialog chuẩn Stitch và kích hoạt accept/reject callbacks', () => {
    const onAccept = vi.fn();
    const onReject = vi.fn();

    confirmationService.confirm({
      header: 'Xác nhận hủy nhiệm vụ?',
      message: 'Nhiệm vụ sẽ chuyển sang trạng thái Đã hủy.',
      acceptLabel: 'Xác nhận hủy',
      rejectLabel: 'Giữ lại',
      acceptButtonStyleClass: 'p-button-danger',
      accept: onAccept,
      reject: onReject,
    });
    fixture.detectChanges();

    const dialog = document.querySelector('[data-testid="global-confirm-dialog"]');
    expect(dialog).toBeTruthy();
    expect(dialog?.getAttribute('data-tone')).toBe('danger');
    const title = dialog?.querySelector('[data-testid="global-confirm-header"]');
    expect(title?.textContent?.trim()).toBe('Xác nhận hủy nhiệm vụ?');
    expect(title?.previousElementSibling?.getAttribute('aria-hidden')).toBe('true');
    expect(document.querySelector('[data-testid="global-confirm-message"]')?.textContent?.trim()).toBe(
      'Nhiệm vụ sẽ chuyển sang trạng thái Đã hủy.',
    );

    const acceptBtn = document.querySelector<HTMLButtonElement>(
      '[data-testid="global-confirm-accept-btn"]',
    );
    expect(acceptBtn?.textContent?.trim()).toBe('Xác nhận hủy');
    acceptBtn?.click();
    fixture.detectChanges();

    expect(onAccept).toHaveBeenCalledTimes(1);
    expect(onReject).not.toHaveBeenCalled();

    confirmationService.confirm({
      header: 'Bỏ thay đổi?',
      message: 'Dữ liệu chưa lưu sẽ bị mất.',
      acceptButtonStyleClass: 'p-button-warning',
      accept: onAccept,
      reject: onReject,
    });
    fixture.detectChanges();

    const warnDialog = document.querySelector('[data-testid="global-confirm-dialog"]');
    expect(warnDialog?.getAttribute('data-tone')).toBe('warn');

    const rejectBtn = document.querySelector<HTMLButtonElement>(
      '[data-testid="global-confirm-reject-btn"]',
    );
    rejectBtn?.click();
    fixture.detectChanges();
    expect(onReject).toHaveBeenCalledTimes(1);
  });

  it('hiển thị ff-system-popup khi AppPopupService.showQuotaExhausted được gọi', () => {
    appPopupService.showQuotaExhausted();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="system-popup-dialog"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="system-popup-title"]')?.textContent?.trim()).toBe(
      'Bạn đã dùng hết lượt AI tháng này',
    );
  });
});
