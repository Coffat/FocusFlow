import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ConfirmationService, MessageService } from 'primeng/api';
import { AuthService } from '../../../core/services/auth.service';
import type { UserProfile } from '../../../models/auth.interface';
import {
  BillingService,
  type BillingConfigResponseDTO,
  type CheckoutResponseDTO,
} from '../../../core/services/billing.service';
import { CheckoutPageComponent } from './checkout-page.component';

describe('CheckoutPageComponent', () => {
  let fixture: ComponentFixture<CheckoutPageComponent>;
  let billingServiceMock: {
    getBillingConfig: ReturnType<typeof vi.fn>;
    createCheckout: ReturnType<typeof vi.fn>;
    getTransaction: ReturnType<typeof vi.fn>;
    cancelTransaction: ReturnType<typeof vi.fn>;
  };
  let authServiceMock: {
    currentUser: ReturnType<typeof signal<UserProfile | null>>;
    refreshSession: ReturnType<typeof vi.fn>;
    checkSession: ReturnType<typeof vi.fn>;
  };

  const paidConfig: BillingConfigResponseDTO = {
    release_mode: 'PAID_ENABLED',
    checkout_enabled: true,
    provider: 'PAYOS',
    status_message: 'Cổng thanh toán sẵn sàng',
    available_methods: [
      {
        method: 'VIETQR',
        provider: 'PAYOS',
        enabled: true,
        display_name: 'VietQR (PayOS) — Chuyển khoản ngân hàng 24/7',
        description: 'Quét mã QR ngân hàng tự động',
        disabled_reason: null,
      },
    ],
    plans: [
      {
        plan_code: 'PREMIUM_MONTHLY',
        name: 'Premium Hàng Tháng',
        amount_vnd: 99000,
        currency: 'VND',
        billing_cycle: 'MONTHLY',
        duration_days: 30,
        ai_monthly_limit: 300,
        max_active_roadmaps: 15,
      },
      {
        plan_code: 'PREMIUM_YEARLY',
        name: 'Premium Hàng Năm',
        amount_vnd: 990000,
        currency: 'VND',
        billing_cycle: 'YEARLY',
        duration_days: 365,
        ai_monthly_limit: 300,
        max_active_roadmaps: 15,
      },
    ],
  };

  const vietqrCheckout: CheckoutResponseDTO = {
    transaction_id: 'tx-vqr-1',
    transaction_ref: 'FF-PM-VQR1',
    plan_code: 'PREMIUM_MONTHLY',
    payment_method: 'VIETQR',
    amount_vnd: 99000,
    currency: 'VND',
    status: 'PENDING',
    provider: 'PAYOS',
    gateway_provider: 'PAYOS',
    checkout_url: 'https://pay.payos.vn/web/vqr1',
    qr_code_url: 'https://img.vietqr.io/image/970422-11223344-compact2.png',
    qr_code_data: '000201010212',
    payment_instructions: {
      bank_bin: '970422',
      bank_name: 'MB Bank',
      bank_account_number: '11223344',
      bank_account_name: 'FOCUSFLOW EDU',
      transfer_content: 'FF PM VQR1',
      deeplink: null,
    },
    expires_at: new Date(Date.now() + 900_000).toISOString(),
    reused_pending: false,
  };

  async function setup(
    config: BillingConfigResponseDTO | null = paidConfig,
    queryParams: Record<string, string> = {},
    user: UserProfile | null = null,
  ): Promise<void> {
    billingServiceMock = {
      getBillingConfig: vi
        .fn()
        .mockReturnValue(
          config
            ? of(config)
            : throwError(
                () =>
                  new HttpErrorResponse({
                    status: 503,
                    error: { detail: 'Không thể tải cấu hình cổng thanh toán.' },
                  }),
              ),
        ),
      createCheckout: vi.fn().mockReturnValue(of(vietqrCheckout)),
      getTransaction: vi.fn(),
      cancelTransaction: vi.fn(),
    };
    authServiceMock = {
      currentUser: signal<UserProfile | null>(user),
      refreshSession: vi.fn().mockReturnValue(of(true)),
      checkSession: vi.fn().mockReturnValue(of(true)),
    };

    await TestBed.configureTestingModule({
      imports: [CheckoutPageComponent],
      providers: [
        provideRouter([]),
        ConfirmationService,
        MessageService,
        { provide: BillingService, useValue: billingServiceMock },
        { provide: AuthService, useValue: authServiceMock },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap(queryParams) } },
        },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(CheckoutPageComponent);
    fixture.detectChanges();
  }

  afterEach(() => {
    TestBed.resetTestingModule();
  });

  it('hiển thị banner FREE_BETA trung thực khi checkout_enabled === false', async () => {
    await setup({
      ...paidConfig,
      release_mode: 'FREE_BETA',
      checkout_enabled: false,
      status_message: 'FocusFlow đang ở chế độ Free Beta.',
    });

    const el = fixture.nativeElement as HTMLElement;
    const banner = el.querySelector('[data-testid="checkout-unavailable-banner"]');
    expect(banner).toBeTruthy();
    expect(banner?.textContent).toContain('FocusFlow đang ở chế độ Free Beta.');
    expect(el.querySelector('[data-testid="create-checkout-btn"]')).toBeNull();
  });

  it('render ảnh VietQR PayOS thật, thông tin chuyển khoản, link PayOS và tiến trình 2 bước', async () => {
    await setup(paidConfig, { plan: 'PREMIUM_MONTHLY', cancelled: '1' });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="checkout-cancelled-return-notice"]')).toBeTruthy();

    const stepperItems = el.querySelectorAll('[data-testid="checkout-stepper"] li');
    expect(stepperItems.length).toBe(2);
    expect(el.querySelector('[data-testid="method-card-VIETQR"]')).toBeTruthy();

    const createBtn = el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement;
    createBtn.click();
    fixture.detectChanges();

    expect(billingServiceMock.createCheckout).toHaveBeenCalledWith('PREMIUM_MONTHLY', 'VIETQR');
    const qrImg = el.querySelector('[data-testid="checkout-vietqr-img"]') as HTMLImageElement;
    expect(qrImg).toBeTruthy();
    expect(qrImg.src).toContain('img.vietqr.io');
    expect(el.querySelector('[data-testid="vietqr-account-number"]')?.textContent).toContain(
      '11223344',
    );
    expect(el.querySelector('[data-testid="vietqr-transfer-content"]')?.textContent).toContain(
      'FF PM VQR1',
    );
    const payosLink = el.querySelector('[data-testid="payos-checkout-link"]') as HTMLAnchorElement;
    expect(payosLink).toBeTruthy();
    expect(payosLink.getAttribute('href')).toBe('https://pay.payos.vn/web/vqr1');
  });

  it('hiển thị cảnh báo và khóa nút tạo mã khi PayOS VietQR chưa khả dụng', async () => {
    await setup({
      ...paidConfig,
      available_methods: [
        {
          method: 'VIETQR',
          provider: 'PAYOS',
          enabled: false,
          display_name: 'VietQR (PayOS)',
          description: 'Chuyển khoản 24/7',
          disabled_reason: 'Chưa cấu hình PayOS trên máy chủ',
        },
      ],
    });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="checkout-all-methods-disabled"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="method-card-VIETQR"]')?.textContent).toContain(
      'Chưa cấu hình PayOS trên máy chủ',
    );
    const createBtn = el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement;
    expect(createBtn.disabled).toBe(true);
  });

  it('hiển thị ff-error-state với mã tra cứu, nút Thử lại và Đóng khi tạo đơn lỗi', async () => {
    await setup(paidConfig);
    const err = new HttpErrorResponse({
      status: 502,
      headers: new HttpHeaders({ 'X-Correlation-ID': 'corr-chk-502' }),
      error: { code: 'PAYMENT_GATEWAY_ERROR', detail: 'Không thể kết nối cổng thanh toán.' },
    });
    billingServiceMock.createCheckout
      .mockReturnValueOnce(throwError(() => err))
      .mockReturnValueOnce(of(vietqrCheckout));

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    const errorAlert = el.querySelector('[data-testid="checkout-error-alert"]');
    expect(errorAlert).toBeTruthy();
    expect(errorAlert?.tagName.toLowerCase()).toBe('ff-error-state');
    expect(errorAlert?.textContent).toContain('Không thể kết nối cổng thanh toán.');
    expect(errorAlert?.querySelector('[data-testid="ff-error-copy-correlation-btn"]')?.textContent).toContain(
      'corr-chk-502',
    );

    const retryBtn = errorAlert?.querySelector('[data-testid="ff-error-retry-btn"]') as HTMLButtonElement;
    expect(retryBtn).toBeTruthy();
    retryBtn.click();
    fixture.detectChanges();

    expect(billingServiceMock.createCheckout).toHaveBeenCalledTimes(2);
    expect(el.querySelector('[data-testid="checkout-error-alert"]')).toBeNull();
    expect(el.querySelector('[data-testid="checkout-vietqr-panel"]')).toBeTruthy();
  });

  it('dùng AppToastService (ủy quyền MessageService) khi sao chép thông tin chuyển khoản', async () => {
    await setup(paidConfig);
    const messageService = TestBed.inject(MessageService);
    const addSpy = vi.spyOn(messageService, 'add');
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: writeTextMock },
      configurable: true,
    });

    await fixture.componentInstance.copyText('bank_account_number', 'Số tài khoản', '11223344');

    expect(writeTextMock).toHaveBeenCalledWith('11223344');
    expect(addSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        severity: 'success',
        summary: 'Đã sao chép',
      }),
    );
  });

  it('mở custom ConfirmPopup khi bấm Hủy đơn hàng và chỉ gọi cancelTransaction khi xác nhận', async () => {
    await setup(paidConfig);
    billingServiceMock.cancelTransaction.mockReturnValue(
      of({ ...vietqrCheckout, status: 'CANCELLED' }),
    );

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    const cancelBtn = el.querySelector('[data-testid="checkout-cancel-btn"]') as HTMLButtonElement;
    cancelBtn.click();
    fixture.detectChanges();

    const popup = document.querySelector('[data-testid="checkout-cancel-confirmpopup"]');
    expect(popup).toBeTruthy();
    expect(popup?.textContent).toContain('Hủy đơn thanh toán');

    const keepBtn = document.querySelector<HTMLButtonElement>(
      '[data-testid="checkout-popup-keep-btn"]',
    );
    expect(keepBtn?.textContent?.trim()).toBe('Giữ lại');
    keepBtn?.click();
    fixture.detectChanges();
    expect(billingServiceMock.cancelTransaction).not.toHaveBeenCalled();

    cancelBtn.click();
    fixture.detectChanges();
    const confirmCancelBtn = document.querySelector<HTMLButtonElement>(
      '[data-testid="checkout-popup-confirm-cancel-btn"]',
    );
    expect(confirmCancelBtn?.textContent?.trim()).toBe('Hủy đơn hàng');
    confirmCancelBtn?.click();
    fixture.detectChanges();

    expect(billingServiceMock.cancelTransaction).toHaveBeenCalledWith('tx-vqr-1');
  });

  it('không render vỏ 2 cột rỗng khi loadConfig() thất bại mà chỉ hiển thị ff-error-state', async () => {
    await setup(null);

    const el = fixture.nativeElement as HTMLElement;
    const errorAlert = el.querySelector('[data-testid="checkout-error-alert"]');
    expect(errorAlert).toBeTruthy();
    expect(errorAlert?.tagName.toLowerCase()).toBe('ff-error-state');
    expect(el.querySelector('[data-testid="create-checkout-btn"]')).toBeNull();
    expect(el.querySelector('[data-testid="plan-card-PREMIUM_MONTHLY"]')).toBeNull();
  });

  it('hiển thị tiêu đề gia hạn và ngày hết hạn cộng dồn cho người dùng đã ở gói Premium', async () => {
    await setup(
      paidConfig,
      {},
      {
        id: 'u-pro-1',
        email: 'pro@focusflow.edu.vn',
        fullName: 'Lan Anh',
        role: 'learner',
        tier: 'PREMIUM',
        premiumExpiresAt: '2027-01-15T00:00:00Z',
        createdAt: '2026-01-01T00:00:00Z',
      },
    );

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('h1')?.textContent).toContain('Gia hạn gói FocusFlow Premium');
    expect(el.querySelector('[data-testid="checkout-renewal-pill"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="checkout-premium-renewal-banner"]')?.textContent).toContain(
      '15/01/2027',
    );
    expect(el.querySelector('[data-testid="checkout-summary-amount"]')?.textContent?.trim()).toBe(
      '99.000đ',
    );
  });

  it('hiển thị nút tải ảnh QR và fallback an toàn khi ảnh VietQR bị lỗi', async () => {
    await setup(paidConfig);
    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="download-vietqr-btn"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="checkout-vietqr-img-fallback"]')).toBeNull();

    fixture.componentInstance.onQrImageError();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="checkout-vietqr-img"]')).toBeNull();
    expect(el.querySelector('[data-testid="checkout-vietqr-img-fallback"]')).toBeTruthy();
  });

  it('hỗ trợ điều hướng bàn phím mũi tên cho danh sách gói dịch vụ', async () => {
    await setup(paidConfig);

    fixture.componentInstance.onPlanKeydown(
      new KeyboardEvent('keydown', { key: 'ArrowRight' }),
      0,
    );
    expect(fixture.componentInstance.store.selectedPlan()).toBe('PREMIUM_YEARLY');

    fixture.componentInstance.onPlanKeydown(
      new KeyboardEvent('keydown', { key: 'ArrowLeft' }),
      1,
    );
    expect(fixture.componentInstance.store.selectedPlan()).toBe('PREMIUM_MONTHLY');
  });

  it('tách biệt hoàn toàn Bước 1 và Bước 2, cho phép Đổi gói và Quay lại mã QR mà không hiển thị PayOS', async () => {
    await setup(paidConfig);
    const el = fixture.nativeElement as HTMLElement;

    // Step 1 visible, Step 2 hidden, zero visible "PayOS" copy
    expect(el.querySelector('[data-testid="checkout-step-1"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="checkout-pending-panel"]')).toBeNull();
    expect(el.textContent).not.toMatch(/payos/i);

    // Transition to Step 2
    (el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="checkout-step-1"]')).toBeNull();
    expect(el.querySelector('[data-testid="checkout-pending-panel"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="payos-checkout-link"]')?.textContent).toContain(
      'Mở cổng thanh toán',
    );
    expect(el.textContent).not.toMatch(/payos/i);

    // Click "Đổi gói" -> return to Step 1 with pending resume banner
    (el.querySelector('[data-testid="checkout-change-plan-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="checkout-step-1"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="checkout-pending-panel"]')).toBeNull();
    expect(el.querySelector('[data-testid="checkout-pending-resume-banner"]')).toBeTruthy();

    // Click "Quay lại mã QR" -> back to Step 2
    (el.querySelector('[data-testid="checkout-resume-qr-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="checkout-step-1"]')).toBeNull();
    expect(el.querySelector('[data-testid="checkout-pending-panel"]')).toBeTruthy();
  });
});
