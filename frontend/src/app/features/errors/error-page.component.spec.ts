import { Location } from '@angular/common';
import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';
import { AuthService, DefaultHomeRoute } from '../../core/services/auth.service';
import { ErrorPageComponent } from './error-page.component';

interface SetupOptions {
  errorCode?: number;
  authenticated?: boolean;
  isAdmin?: boolean;
  queryParams?: Record<string, string>;
  historyState?: Record<string, unknown>;
}

describe('ErrorPageComponent', () => {
  const isAuthenticatedSignal = signal<boolean>(false);
  const isAdminSignal = signal<boolean>(false);
  const defaultHomeRouteSignal = signal<DefaultHomeRoute>('/dashboard');

  async function setup(options: SetupOptions = {}): Promise<{
    fixture: ComponentFixture<ErrorPageComponent>;
    component: ErrorPageComponent;
    locationBackSpy: ReturnType<typeof vi.fn>;
    router: Router;
  }> {
    isAuthenticatedSignal.set(options.authenticated ?? false);
    isAdminSignal.set(options.isAdmin ?? false);
    defaultHomeRouteSignal.set(options.isAdmin ? '/admin' : '/dashboard');

    window.history.replaceState(options.historyState ?? {}, '', '/');

    const data: Record<string, unknown> =
      options.errorCode !== undefined ? { errorCode: options.errorCode } : {};
    const paramMap = convertToParamMap(options.queryParams ?? {});
    const locationBackSpy = vi.fn();

    await TestBed.configureTestingModule({
      imports: [ErrorPageComponent],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            data: of(data),
            queryParamMap: of(paramMap),
            snapshot: {
              data,
              queryParamMap: paramMap,
            },
          },
        },
        {
          provide: AuthService,
          useValue: {
            isAuthenticated: isAuthenticatedSignal.asReadonly(),
            isAdmin: isAdminSignal.asReadonly(),
            defaultHomeRoute: defaultHomeRouteSignal.asReadonly(),
          },
        },
        {
          provide: Location,
          useValue: {
            back: locationBackSpy,
          },
        },
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(ErrorPageComponent);
    const component = fixture.componentInstance;
    const router = TestBed.inject(Router);
    fixture.detectChanges();

    return { fixture, component, locationBackSpy, router };
  }

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    window.history.replaceState({}, '', '/');
  });

  it('should default to 404 for guest with Trang chủ CTA and guest quick links', async () => {
    const { fixture } = await setup({
      authenticated: false,
      queryParams: { from: '/khong-ton-tai' },
    });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('main')).toBeTruthy();
    expect(el.querySelector('h1')?.textContent).toContain('Không tìm thấy trang này');
    expect(el.querySelector('[data-testid="error-svg-404"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="error-requested-path"]')?.textContent?.trim()).toBe(
      '/khong-ton-tai',
    );

    const primaryCta = el.querySelector<HTMLAnchorElement>('[data-testid="error-primary-cta"]');
    expect(primaryCta?.textContent).toContain('Về Trang chủ');
    expect(primaryCta?.getAttribute('href')).toBe('/');

    const quickNav = el.querySelector('[data-testid="error-404-quick-links"]');
    expect(quickNav?.textContent).toContain('Trang chủ');
    expect(quickNav?.textContent).toContain('Tính năng');
    expect(quickNav?.textContent).toContain('Bảng giá');
    expect(quickNav?.textContent).not.toContain('Roadmap Hub');
  });

  it('should render authenticated CTA and authenticated quick links on 404', async () => {
    const { fixture } = await setup({
      errorCode: 404,
      authenticated: true,
    });

    const el = fixture.nativeElement as HTMLElement;
    const primaryCta = el.querySelector<HTMLAnchorElement>('[data-testid="error-primary-cta"]');
    expect(primaryCta?.textContent).toContain('Về Tổng quan');
    expect(primaryCta?.getAttribute('href')).toBe('/dashboard');

    const quickNav = el.querySelector('[data-testid="error-404-quick-links"]');
    expect(quickNav?.textContent).toContain('Tổng quan');
    expect(quickNav?.textContent).toContain('Roadmap Hub');
    expect(quickNav?.textContent).toContain('Thời khóa biểu');
    expect(quickNav?.textContent).toContain('Hàng đợi Task');
  });

  it('should render Admin Portal primary CTA on 404 when authenticated as ADMIN', async () => {
    const { fixture } = await setup({
      errorCode: 404,
      authenticated: true,
      isAdmin: true,
    });

    const el = fixture.nativeElement as HTMLElement;
    const primaryCta = el.querySelector<HTMLAnchorElement>('[data-testid="error-primary-cta"]');
    expect(primaryCta?.textContent).toContain('Về Admin Portal');
    expect(primaryCta?.getAttribute('href')).toBe('/admin');
  });

  it('should render 403 permission error with switch-account link and back action', async () => {
    const { fixture, component, locationBackSpy } = await setup({
      errorCode: 403,
      authenticated: true,
      queryParams: { from: '/admin' },
    });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('h1')?.textContent).toContain('Bạn chưa có quyền vào trang này');
    expect(el.querySelector('[data-testid="error-svg-403"]')).toBeTruthy();
    expect(
      el.querySelector<HTMLAnchorElement>('[data-testid="error-switch-account-link"]')?.getAttribute('href'),
    ).toBe('/sign-in');

    vi.spyOn(window.history, 'length', 'get').mockReturnValue(3);
    component.goBack();
    expect(locationBackSpy).toHaveBeenCalledTimes(1);
  });

  it('should render 500 server error and client crash variant with reassuring note', async () => {
    const { fixture } = await setup({
      errorCode: 500,
      authenticated: true,
      historyState: { source: 'client', correlationId: 'corr-500-xyz' },
    });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="error-svg-500"]')).toBeTruthy();
    expect(el.querySelector('h1')?.textContent).toContain('Trang vừa gặp lỗi hiển thị');
    expect(el.querySelector('[data-testid="error-reassuring-note"]')?.textContent).toContain(
      'Dữ liệu học tập và tiến độ của bạn vẫn được bảo toàn',
    );
    expect(el.querySelector('[data-testid="error-reload-btn"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="error-copy-correlation-btn"]')?.textContent).toContain(
      'corr-500-xyz',
    );
  });

  it('should run timestamp-based countdown on 503 and enable retry button when elapsed', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-28T09:00:00Z'));

    const { fixture, component } = await setup({
      errorCode: 503,
      authenticated: false,
      historyState: { retryAfterSeconds: 3 },
    });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="error-svg-503"]')).toBeTruthy();
    expect(component.remainingSeconds()).toBe(3);

    const retryBtn = el.querySelector<HTMLButtonElement>('[data-testid="error-retry-service-btn"]');
    expect(retryBtn?.disabled).toBe(true);
    expect(el.querySelector('[data-testid="error-retry-countdown"]')?.textContent).toContain('3');

    vi.advanceTimersByTime(1000);
    fixture.detectChanges();
    expect(component.remainingSeconds()).toBe(2);

    vi.advanceTimersByTime(2000);
    fixture.detectChanges();
    expect(component.remainingSeconds()).toBe(0);
    expect(component.canRetryNow()).toBe(true);
    expect(retryBtn?.disabled).toBe(false);
    expect(retryBtn?.textContent).toContain('Thử lại ngay');
  });

  it('should copy correlationId from query params with polite status feedback', async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    });

    const { fixture, component } = await setup({
      errorCode: 500,
      queryParams: { correlationId: 'corr-query-777' },
    });

    const el = fixture.nativeElement as HTMLElement;
    const copyBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="error-copy-correlation-btn"]',
    );
    copyBtn?.click();
    fixture.detectChanges();

    expect(writeText).toHaveBeenCalledWith('corr-query-777');
    expect(el.querySelector('[data-testid="error-copy-feedback"]')?.textContent).toContain(
      'Đã sao chép',
    );

    vi.advanceTimersByTime(2000);
    fixture.detectChanges();
    expect(component.copied()).toBe(false);
  });
});
