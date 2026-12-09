import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { ErrorStateComponent } from './error-state.component';

describe('ErrorStateComponent', () => {
  let fixture: ComponentFixture<ErrorStateComponent>;
  let component: ErrorStateComponent;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ErrorStateComponent],
      providers: [provideRouter([])],
    }).compileComponents();

    fixture = TestBed.createComponent(ErrorStateComponent);
    component = fixture.componentInstance;
    fixture.componentRef.setInput('message', 'Không thể kết nối tới máy chủ phân tích.');
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('should render alert card with default title, message, and retry button', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[role="alert"]')).toBeTruthy();
    expect(el.textContent).toContain('Không thể tải dữ liệu');
    expect(el.textContent).toContain('Không thể kết nối tới máy chủ phân tích.');

    const retrySpy = vi.fn();
    component.retry.subscribe(retrySpy);

    const retryBtn = el.querySelector<HTMLButtonElement>('[data-testid="ff-error-retry-btn"]');
    expect(retryBtn).toBeTruthy();
    expect(retryBtn?.textContent).toContain('Thử lại');
    retryBtn?.click();
    expect(retrySpy).toHaveBeenCalledTimes(1);
  });

  it('should hide retry button when showRetry is false, hide code tag by default, and show code tag only when showTechnicalCode is true', () => {
    fixture.componentRef.setInput('showRetry', false);
    fixture.componentRef.setInput('code', 'AI_GATEWAY_TIMEOUT');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="ff-error-retry-btn"]')).toBeNull();
    expect(el.querySelector('[data-testid="ff-error-code-tag"]')).toBeNull();

    fixture.componentRef.setInput('showTechnicalCode', true);
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="ff-error-code-tag"]')?.textContent?.trim()).toBe(
      'AI_GATEWAY_TIMEOUT',
    );
  });

  it('should use role="status" and aria-live="polite" when tone is warn or info', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('section')?.getAttribute('role')).toBe('alert');
    expect(el.querySelector('section')?.getAttribute('aria-live')).toBe('assertive');

    fixture.componentRef.setInput('tone', 'warn');
    fixture.detectChanges();
    expect(el.querySelector('section')?.getAttribute('role')).toBe('status');
    expect(el.querySelector('section')?.getAttribute('aria-live')).toBe('polite');

    fixture.componentRef.setInput('tone', 'info');
    fixture.detectChanges();
    expect(el.querySelector('section')?.getAttribute('role')).toBe('status');
    expect(el.querySelector('section')?.getAttribute('aria-live')).toBe('polite');
    expect(component.iconName()).toBe('info');
  });

  it('should render secondary CTA as button or routerLink and handle dismiss', () => {
    const secondarySpy = vi.fn();
    const dismissSpy = vi.fn();
    component.secondaryAction.subscribe(secondarySpy);
    component.dismiss.subscribe(dismissSpy);

    fixture.componentRef.setInput('secondaryActionLabel', 'Lập lịch thủ công');
    fixture.componentRef.setInput('dismissible', true);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const secondaryBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="ff-error-secondary-btn"]',
    );
    expect(secondaryBtn).toBeTruthy();
    secondaryBtn?.click();
    expect(secondarySpy).toHaveBeenCalledTimes(1);

    const dismissBtn = el.querySelector<HTMLButtonElement>('[data-testid="ff-error-dismiss-btn"]');
    dismissBtn?.click();
    expect(dismissSpy).toHaveBeenCalledTimes(1);

    fixture.componentRef.setInput('secondaryRouterLink', '/roadmaps');
    fixture.detectChanges();
    const secondaryLink = el.querySelector<HTMLAnchorElement>(
      '[data-testid="ff-error-secondary-link"]',
    );
    expect(secondaryLink).toBeTruthy();
    expect(secondaryLink?.getAttribute('href')).toBe('/roadmaps');
  });

  it('should copy correlationId and show aria-live feedback', () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    });

    fixture.componentRef.setInput('correlationId', 'corr-err-999');
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const copyBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="ff-error-copy-correlation-btn"]',
    );
    expect(copyBtn?.textContent).toContain('Mã hỗ trợ:');
    expect(copyBtn?.textContent).toContain('corr-err-999');

    copyBtn?.click();
    fixture.detectChanges();
    expect(writeText).toHaveBeenCalledWith('corr-err-999');
    expect(el.querySelector('[aria-live="polite"]')?.textContent).toContain('Đã sao chép');

    vi.advanceTimersByTime(2000);
    fixture.detectChanges();
    expect(component.copied()).toBe(false);
  });
});
