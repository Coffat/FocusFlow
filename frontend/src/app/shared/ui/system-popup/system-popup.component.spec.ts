import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppPopupService } from '../../../core/services/app-popup.service';
import { SystemPopupComponent } from './system-popup.component';

describe('SystemPopupComponent', () => {
  let fixture: ComponentFixture<SystemPopupComponent>;
  let appPopup: AppPopupService;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SystemPopupComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(SystemPopupComponent);
    appPopup = TestBed.inject(AppPopupService);
    fixture.detectChanges();
  });

  it('không render dialog khi activePopup === null', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="system-popup-dialog"]')).toBeNull();
  });

  it('render đầy đủ badge, title, message, note và nút hành động khi mở popup', () => {
    const primaryHandler = vi.fn();
    const secondaryHandler = vi.fn();

    appPopup.open({
      tone: 'upgrade',
      badge: '30/30 lượt · Gói Miễn phí',
      title: 'Bạn đã dùng hết lượt AI tháng này',
      message: 'Hãy nâng cấp hoặc lập lịch thủ công.',
      note: 'Gói Premium mở khóa 300 lượt/tháng',
      primaryAction: { label: 'Nâng cấp Premium', handler: primaryHandler },
      secondaryAction: { label: 'Lập lịch thủ công', handler: secondaryHandler },
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const dialog = el.querySelector('[data-testid="system-popup-dialog"]');
    expect(dialog).toBeTruthy();
    expect(dialog?.getAttribute('role')).toBe('dialog');
    expect(dialog?.getAttribute('aria-modal')).toBe('true');
    expect(dialog?.getAttribute('data-tone')).toBe('upgrade');
    expect(el.querySelector('[data-testid="system-popup-badge"]')?.textContent?.trim()).toBe(
      '30/30 lượt · Gói Miễn phí',
    );
    expect(el.querySelector('[data-testid="system-popup-title"]')?.textContent?.trim()).toBe(
      'Bạn đã dùng hết lượt AI tháng này',
    );
    expect(el.querySelector('[data-testid="system-popup-message"]')?.textContent?.trim()).toBe(
      'Hãy nâng cấp hoặc lập lịch thủ công.',
    );
    expect(el.querySelector('[data-testid="system-popup-note"]')?.textContent?.trim()).toBe(
      'Gói Premium mở khóa 300 lượt/tháng',
    );

    (el.querySelector('[data-testid="system-popup-primary-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(primaryHandler).toHaveBeenCalledTimes(1);
    expect(appPopup.activePopup()).toBeNull();
  });

  it('đóng popup khi nhấn nút ×, Escape hoặc click backdrop khi dismissible=true', () => {
    appPopup.open({
      tone: 'warn',
      title: 'Cảnh báo',
      message: 'Nội dung cảnh báo',
      primaryAction: { label: 'OK' },
      dismissible: true,
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('[data-testid="system-popup-close-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(appPopup.activePopup()).toBeNull();

    appPopup.open({
      tone: 'info',
      title: 'Thông báo',
      message: 'Nhấn Escape để đóng',
      primaryAction: { label: 'OK' },
    });
    fixture.detectChanges();

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(appPopup.activePopup()).toBeNull();

    appPopup.open({
      tone: 'info',
      title: 'Thông báo 2',
      message: 'Click backdrop để đóng',
      primaryAction: { label: 'OK' },
    });
    fixture.detectChanges();

    const backdrop = el.querySelector('[data-testid="system-popup-backdrop"]') as HTMLElement;
    backdrop.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    fixture.detectChanges();
    expect(appPopup.activePopup()).toBeNull();
  });

  it('không đóng khi dismissible=false với Escape hoặc click backdrop', () => {
    appPopup.open({
      tone: 'danger',
      title: 'Bắt buộc xác nhận',
      message: 'Không thể đóng nhanh.',
      primaryAction: { label: 'Xác nhận' },
      dismissible: false,
    });
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="system-popup-close-btn"]')).toBeNull();

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    const backdrop = el.querySelector('[data-testid="system-popup-backdrop"]') as HTMLElement;
    backdrop.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    fixture.detectChanges();

    expect(appPopup.activePopup()).not.toBeNull();
  });
});
