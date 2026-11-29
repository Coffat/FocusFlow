import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppPopupService } from './app-popup.service';

describe('AppPopupService', () => {
  let service: AppPopupService;
  let router: Router;
  let storageMap: Map<string, string>;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 10, 28, 10, 0, 0));
    storageMap = new Map<string, string>();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => storageMap.get(key) ?? null,
      setItem: (key: string, value: string) => {
        storageMap.set(key, value);
      },
      removeItem: (key: string) => {
        storageMap.delete(key);
      },
      clear: () => {
        storageMap.clear();
      },
    });

    TestBed.configureTestingModule({
      providers: [provideRouter([])],
    });

    service = TestBed.inject(AppPopupService);
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('mở và đóng popup qua open() và close()', () => {
    expect(service.activePopup()).toBeNull();

    service.open({
      tone: 'info',
      title: 'Thông báo hệ thống',
      message: 'Nội dung chi tiết',
      primaryAction: { label: 'Đã hiểu' },
    });

    expect(service.activePopup()).toEqual(
      expect.objectContaining({
        tone: 'info',
        title: 'Thông báo hệ thống',
        dismissible: true,
      }),
    );

    service.close();
    expect(service.activePopup()).toBeNull();
  });

  it('confirmAction gọi handler, điều hướng routerLink và đóng popup', () => {
    const handler = vi.fn();
    service.open({
      tone: 'success',
      title: 'Hoàn tất',
      message: 'Chuyển hướng ngay',
      primaryAction: {
        label: 'Đi tới lịch',
        routerLink: '/schedule',
        handler,
      },
    });

    const popup = service.activePopup();
    expect(popup).not.toBeNull();
    service.confirmAction(popup!.primaryAction);

    expect(service.activePopup()).toBeNull();
    expect(handler).toHaveBeenCalledTimes(1);
    expect(router.navigateByUrl).toHaveBeenCalledWith('/schedule');
  });

  it('showQuotaExhausted mở modal upgrade chuẩn Stitch và chống mở trùng trong 3000ms', () => {
    service.showQuotaExhausted();
    const first = service.activePopup();
    expect(first?.tone).toBe('upgrade');
    expect(first?.badge).toBe('30/30 lượt · Gói Miễn phí');
    expect(first?.title).toBe('Bạn đã dùng hết lượt AI tháng này');
    expect(first?.primaryAction).toEqual({
      label: 'Nâng cấp Premium',
      routerLink: '/checkout',
      variant: 'primary',
    });
    expect(first?.secondaryAction).toEqual({
      label: 'Lập lịch thủ công',
      routerLink: '/tasks',
      handler: undefined,
      variant: 'secondary',
    });

    service.close();
    vi.advanceTimersByTime(2_999);
    service.showQuotaExhausted();
    expect(service.activePopup()).toBeNull();

    vi.advanceTimersByTime(1);
    const manualFallback = vi.fn();
    service.showQuotaExhausted({
      onManualFallback: manualFallback,
      message: 'Thông điệp tùy chỉnh',
    });
    const reopened = service.activePopup();
    expect(reopened?.message).toBe('Thông điệp tùy chỉnh');
    expect(reopened?.secondaryAction?.routerLink).toBeUndefined();
    expect(reopened?.secondaryAction?.handler).toBe(manualFallback);
  });

  it('showBillingDowngradedOnceDaily chỉ hiển thị 1 lần mỗi ngày theo localStorage', () => {
    const firstShown = service.showBillingDowngradedOnceDaily({
      id: 'notif-downgrade-1',
      title: 'Gói Premium đã hết hạn',
      content: 'Tài khoản đã chuyển về gói Miễn phí.',
    });

    expect(firstShown).toBe(true);
    expect(storageMap.get('ff_downgrade_popup_seen_date')).toBe('2026-11-28');
    expect(service.activePopup()).toEqual(
      expect.objectContaining({
        tone: 'warn',
        badge: 'Gói dịch vụ',
        title: 'Gói Premium đã hết hạn',
        message: 'Tài khoản đã chuyển về gói Miễn phí.',
        primaryAction: {
          label: 'Gia hạn Premium',
          routerLink: '/checkout',
          variant: 'primary',
        },
        secondaryAction: {
          label: 'Xem lộ trình',
          routerLink: '/roadmaps',
          variant: 'secondary',
        },
      }),
    );

    service.close();
    const secondShownSameDay = service.showBillingDowngradedOnceDaily({
      id: 'notif-downgrade-2',
      title: 'Gói Premium đã hết hạn',
      content: '',
    });
    expect(secondShownSameDay).toBe(false);
    expect(service.activePopup()).toBeNull();

    vi.setSystemTime(new Date(2026, 10, 29, 8, 0, 0));
    const thirdShownNextDay = service.showBillingDowngradedOnceDaily({
      id: 'notif-downgrade-3',
      title: 'Gói Premium đã hết hạn',
      content: '',
    });
    expect(thirdShownNextDay).toBe(true);
    expect(storageMap.get('ff_downgrade_popup_seen_date')).toBe('2026-11-29');
    expect(service.activePopup()?.message).toContain('Tài khoản đã chuyển về gói Miễn phí');
  });
});
