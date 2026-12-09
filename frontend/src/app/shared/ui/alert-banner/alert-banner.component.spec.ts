import { Component } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { vi } from 'vitest';
import { AlertBannerComponent } from './alert-banner.component';

@Component({
  standalone: true,
  imports: [AlertBannerComponent],
  template: `
    <ff-alert-banner severity="warn" message="Cảnh báo lịch học">
      <button ffAlertActions type="button" data-testid="projected-action-btn">
        Tối ưu lại lịch
      </button>
    </ff-alert-banner>
  `,
})
class ProjectedActionsHostComponent {}

describe('AlertBannerComponent', () => {
  let fixture: ComponentFixture<AlertBannerComponent>;
  let component: AlertBannerComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AlertBannerComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(AlertBannerComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('message', 'Hạn mức AI còn lại 2 lượt trong ngày.');
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('should default to info severity with role="status" and render message', () => {
    const el = fixture.nativeElement as HTMLElement;
    const banner = el.querySelector('[role="status"]');
    expect(banner).toBeTruthy();
    expect(component.iconName()).toBe('info');
    expect(el.textContent).toContain('Hạn mức AI còn lại 2 lượt trong ngày.');
  });

  it('should map severity to role, aria-live and Lucide icon correctly', () => {
    const el = fixture.nativeElement as HTMLElement;

    expect(el.querySelector('[role="status"]')?.getAttribute('aria-live')).toBe('polite');

    fixture.componentRef.setInput('severity', 'warn');
    fixture.detectChanges();
    const warnBanner = el.querySelector('[role="alert"]');
    expect(warnBanner).toBeTruthy();
    expect(warnBanner?.getAttribute('aria-live')).toBe('polite');
    expect(component.iconName()).toBe('alert-triangle');

    fixture.componentRef.setInput('severity', 'error');
    fixture.detectChanges();
    const errorBanner = el.querySelector('[role="alert"]');
    expect(errorBanner).toBeTruthy();
    expect(errorBanner?.getAttribute('aria-live')).toBe('assertive');
    expect(component.iconName()).toBe('circle-x');

    fixture.componentRef.setInput('severity', 'success');
    fixture.detectChanges();
    const successBanner = el.querySelector('[role="status"]');
    expect(successBanner).toBeTruthy();
    expect(successBanner?.getAttribute('aria-live')).toBe('polite');
    expect(component.iconName()).toBe('check-circle-2');
  });

  it('should render projected ffAlertActions inside the banner container', () => {
    const hostFixture = TestBed.createComponent(ProjectedActionsHostComponent);
    hostFixture.detectChanges();
    const hostEl = hostFixture.nativeElement as HTMLElement;
    const bannerEl = hostEl.querySelector('ff-alert-banner [role="alert"]');
    const projectedBtn = bannerEl?.querySelector('[data-testid="projected-action-btn"]');
    expect(projectedBtn).toBeTruthy();
    expect(projectedBtn?.textContent?.trim()).toBe('Tối ưu lại lịch');
  });

  it('should render optional title, emit actionClick and dismiss', () => {
    const actionSpy = vi.fn();
    const dismissSpy = vi.fn();
    component.actionClick.subscribe(actionSpy);
    component.dismiss.subscribe(dismissSpy);

    fixture.componentRef.setInput('title', 'Chế độ dùng thử');
    fixture.componentRef.setInput('actionLabel', 'Xem gói Premium');
    fixture.componentRef.setInput('dismissible', true);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Chế độ dùng thử');

    const buttons = Array.from(el.querySelectorAll('button'));
    const actionBtn = buttons.find((b) => b.textContent?.includes('Xem gói Premium'));
    const dismissBtn = el.querySelector<HTMLButtonElement>('[data-testid="ff-alert-dismiss-btn"]');

    expect(dismissBtn?.getAttribute('aria-label')).toBe('Đóng thông báo');
    actionBtn?.click();
    dismissBtn?.click();

    expect(actionSpy).toHaveBeenCalledTimes(1);
    expect(dismissSpy).toHaveBeenCalledTimes(1);
  });

  it('should copy correlationId with aria-live feedback and clean up timeout on destroy', () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    });

    fixture.componentRef.setInput('correlationId', 'corr-banner-123');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const copyBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="ff-alert-copy-correlation-btn"]',
    );
    expect(copyBtn).toBeTruthy();

    copyBtn?.click();
    fixture.detectChanges();

    expect(writeText).toHaveBeenCalledWith('corr-banner-123');
    expect(component.copied()).toBe(true);
    expect(el.querySelector('[aria-live="polite"]')?.textContent).toContain('Đã sao chép');

    vi.advanceTimersByTime(2000);
    fixture.detectChanges();
    expect(component.copied()).toBe(false);

    // Trigger again and destroy before timeout finishes
    copyBtn?.click();
    expect(component.copied()).toBe(true);
    fixture.destroy();
    vi.advanceTimersByTime(2500);
  });
});
