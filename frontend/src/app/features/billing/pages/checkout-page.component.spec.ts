import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ConfirmationService, MessageService } from 'primeng/api';
import { AuthService } from '../../../core/services/auth.service';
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
    confirmMockCheckout: ReturnType<typeof vi.fn>;
  };
  let authServiceMock: {
    refreshSession: ReturnType<typeof vi.fn>;
    checkSession: ReturnType<typeof vi.fn>;
  };

  const paidConfig: BillingConfigResponseDTO = {
    release_mode: 'PAID_ENABLED',
    checkout_enabled: true,
    mock_confirm_enabled: true,
    provider: 'local_mock',
    status_message: 'Cổng thanh toán sẵn sàng',
    available_methods: [
      {
        method: 'VIETQR',
        provider: 'PAYOS',
        enabled: true,
        display_name: 'VietQR — Chuyển khoản ngân hàng 24/7',
        description: 'Quét mã QR ngân hàng tự động',
        is_mock: true,
        disabled_reason: null,
      },
      {
        method: 'MOMO',
        provider: 'MOMO',
        enabled: true,
        display_name: 'Ví MoMo',
        description: 'Thanh toán qua ví điện tử MoMo',
        is_mock: true,
        disabled_reason: null,
      },
      {
        method: 'VNPAY',
        provider: 'VNPAY',
        enabled: false,
        display_name: 'VNPay',
        description: 'ATM / QR / Thẻ quốc tế',
        is_mock: false,
        disabled_reason: 'Chưa cấu hình VNPay trên máy chủ',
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
    provider: 'MOCK',
    gateway_provider: 'MOCK',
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
    is_mock_provider: true,
    reused_pending: false,
  };

  async function setup(
    config: BillingConfigResponseDTO = paidConfig,
    queryParams: Record<string, string> = {},
  ): Promise<void> {
    billingServiceMock = {
      getBillingConfig: vi.fn().mockReturnValue(of(config)),
      createCheckout: vi.fn().mockReturnValue(of(vietqrCheckout)),
      getTransaction: vi.fn(),
      cancelTransaction: vi.fn(),
      confirmMockCheckout: vi
        .fn()
        .mockReturnValue(of({ status: 'PAID', transaction_id: 'tx-vqr-1', already_processed: false })),
    };
    authServiceMock = {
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

  it('render ảnh VietQR thật, thông tin chuyển khoản, disable phương thức chưa bật và hỗ trợ mock confirm -> PAID', async () => {
    await setup(paidConfig, { plan: 'PREMIUM_MONTHLY', cancelled: '1' });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="checkout-cancelled-return-notice"]')).toBeTruthy();

    const vnpayCard = el.querySelector('[data-testid="method-card-VNPAY"]') as HTMLButtonElement;
    expect(vnpayCard.disabled).toBe(true);
    expect(vnpayCard.textContent).toContain('Chưa cấu hình VNPay');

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

    const mockConfirmBtn = el.querySelector(
      '[data-testid="checkout-mock-confirm-btn"]',
    ) as HTMLButtonElement;
    expect(mockConfirmBtn).toBeTruthy();
    mockConfirmBtn.click();
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="checkout-paid-card"]')).toBeTruthy();
    expect(authServiceMock.refreshSession).toHaveBeenCalledTimes(1);
  });

  it('render CTA chuyển hướng và deeplink khi tạo đơn MoMo', async () => {
    await setup(paidConfig);
    const momoCheckout: CheckoutResponseDTO = {
      ...vietqrCheckout,
      payment_method: 'MOMO',
      qr_code_url: null,
      checkout_url: 'https://payment.momo.vn/pay/123',
      payment_instructions: { deeplink: 'momo://pay/123' },
    };
    billingServiceMock.createCheckout.mockReturnValue(of(momoCheckout));

    const el = fixture.nativeElement as HTMLElement;
    (el.querySelector('[data-testid="method-card-MOMO"]') as HTMLButtonElement).click();
    fixture.detectChanges();
    (el.querySelector('[data-testid="create-checkout-btn"]') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(billingServiceMock.createCheckout).toHaveBeenCalledWith('PREMIUM_MONTHLY', 'MOMO');
    const cta = el.querySelector('[data-testid="gateway-redirect-cta"]') as HTMLAnchorElement;
    expect(cta).toBeTruthy();
    expect(cta.textContent).toContain('Thanh toán qua MoMo');
    expect(cta.getAttribute('href')).toBe('https://payment.momo.vn/pay/123');
    expect(el.querySelector('[data-testid="momo-deeplink-btn"]')).toBeTruthy();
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
});
