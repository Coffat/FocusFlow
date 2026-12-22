import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AuthService } from '../../../core/services/auth.service';
import type { UserProfile } from '../../../models/auth.interface';
import {
  BillingService,
  type PaymentTransactionDTO,
} from '../../../core/services/billing.service';
import { BillingResultPageComponent } from './billing-result-page.component';

describe('BillingResultPageComponent', () => {
  let fixture: ComponentFixture<BillingResultPageComponent>;
  let billingServiceMock: {
    getTransactionByRef: ReturnType<typeof vi.fn>;
  };
  let authServiceMock: {
    currentUser: ReturnType<typeof signal<UserProfile | null>>;
    refreshSession: ReturnType<typeof vi.fn>;
    checkSession: ReturnType<typeof vi.fn>;
  };

  function makeTx(status: string): PaymentTransactionDTO {
    return {
      id: 'tx-res-1',
      transaction_ref: 'FF-PM-RESULT1',
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VIETQR',
      amount_vnd: 99000,
      currency: 'VND',
      status,
      provider: 'PAYOS',
      checkout_url: 'https://pay.payos.vn/web/result1',
      qr_code_url: 'https://img.vietqr.io/image/970422-11223344-compact2.png',
      qr_code_data: '000201010212',
      payment_instructions: null,
      expires_at: '2026-11-27T11:00:00Z',
      webhook_signature_verified: status === 'PAID',
      late_payment_reconciled: false,
      manual_reconciled: false,
      failure_reason: status === 'FAILED' ? 'Giao dịch bị từ chối bởi ngân hàng' : null,
      provider_txn_id: status === 'PAID' ? 'PAYOS-888' : null,
      paid_at: status === 'PAID' ? '2026-11-27T10:05:00Z' : null,
      created_at: '2026-11-27T10:00:00Z',
    };
  }

  async function setup(queryParams: Record<string, string>): Promise<void> {
    await TestBed.configureTestingModule({
      imports: [BillingResultPageComponent],
      providers: [
        provideRouter([]),
        { provide: BillingService, useValue: billingServiceMock },
        { provide: AuthService, useValue: authServiceMock },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap(queryParams) } },
        },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(BillingResultPageComponent);
    fixture.detectChanges();
  }

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-27T10:00:00Z'));
    billingServiceMock = {
      getTransactionByRef: vi.fn(),
    };
    authServiceMock = {
      currentUser: signal<UserProfile | null>(null),
      refreshSession: vi.fn().mockReturnValue(of(true)),
      checkSession: vi.fn().mockReturnValue(of(true)),
    };
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.useRealTimers();
  });

  it('KHÔNG tin status=PAID và code=00 trên URL từ PayOS: nếu backend trả FAILED vẫn hiển thị thất bại', async () => {
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('FAILED')));

    await setup({ ref: 'FF-PM-RESULT1', code: '00', status: 'PAID', cancel: 'false' });

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledWith('FF-PM-RESULT1');
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="billing-result-paid"]')).toBeNull();
    expect(el.querySelector('[data-testid="billing-result-unsuccessful"]')).toBeTruthy();
    expect(authServiceMock.refreshSession).not.toHaveBeenCalled();
  });

  it('poll mỗi 2.5s khi PENDING cho tới khi backend xác nhận PAID và refresh session (hỗ trợ orderCode PayOS)', async () => {
    billingServiceMock.getTransactionByRef
      .mockReturnValueOnce(of(makeTx('PENDING')))
      .mockReturnValueOnce(of(makeTx('PAID')));

    await setup({ orderCode: '123456789', code: '00', status: 'PAID' });

    const el = fixture.nativeElement as HTMLElement;
    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledWith('123456789');
    expect(el.querySelector('[data-testid="billing-result-polling"]')).toBeTruthy();

    vi.advanceTimersByTime(2500);
    fixture.detectChanges();

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledTimes(2);
    expect(el.querySelector('[data-testid="billing-result-paid"]')).toBeTruthy();
    expect(authServiceMock.refreshSession).toHaveBeenCalledTimes(1);
  });

  it('chuyển sang trạng thái timeout sau 30 giây nếu IPN chưa về', async () => {
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('PENDING')));

    await setup({ ref: 'FF-PM-RESULT1' });
    expect(fixture.nativeElement.querySelector('[data-testid="billing-result-polling"]')).toBeTruthy();

    vi.advanceTimersByTime(31000);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('[data-testid="billing-result-timeout"]')).toBeTruthy();
  });

  it('hiển thị missing_ref khi URL không có ref hoặc orderCode', async () => {
    await setup({});
    expect(billingServiceMock.getTransactionByRef).not.toHaveBeenCalled();
    expect(
      fixture.nativeElement.querySelector('[data-testid="billing-result-missing-ref"]'),
    ).toBeTruthy();
  });

  it('hiển thị ff-error-state với mã tra cứu và nút thử lại (billing-result-retry-btn) khi xác minh lỗi HTTP', async () => {
    const err = new HttpErrorResponse({
      status: 503,
      headers: new HttpHeaders({ 'X-Correlation-ID': 'corr-res-503' }),
      error: { code: 'BILLING_UNAVAILABLE', detail: 'Dịch vụ thanh toán tạm thời gián đoạn.' },
    });
    billingServiceMock.getTransactionByRef
      .mockReturnValueOnce(throwError(() => err))
      .mockReturnValueOnce(of(makeTx('PAID')));

    await setup({ ref: 'FF-PM-RESULT1', code: '00', status: 'PAID' });

    const el = fixture.nativeElement as HTMLElement;
    const panel = el.querySelector('[data-testid="billing-result-unsuccessful"]');
    expect(panel).toBeTruthy();
    expect(panel?.querySelector('ff-error-state')).toBeTruthy();
    expect(panel?.textContent).toContain('Dịch vụ thanh toán tạm thời gián đoạn.');
    expect(panel?.querySelector('[data-testid="ff-error-copy-correlation-btn"]')?.textContent).toContain(
      'corr-res-503',
    );

    const retryBtn = panel?.querySelector(
      '[data-testid="billing-result-retry-btn"]',
    ) as HTMLButtonElement;
    expect(retryBtn).toBeTruthy();
    retryBtn.click();
    fixture.detectChanges();

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledTimes(2);
    expect(el.querySelector('[data-testid="billing-result-paid"]')).toBeTruthy();
    expect(authServiceMock.refreshSession).toHaveBeenCalledTimes(1);
  });

  it('làm sạch ref phòng thủ khi URL chứa dấu ? nối thêm từ cổng PayOS', async () => {
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('PAID')));

    await setup({ ref: 'FF-PM-RESULT1?code=00&status=PAID' });

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledWith('FF-PM-RESULT1');
    expect(fixture.componentInstance.transactionRef()).toBe('FF-PM-RESULT1');
  });

  it('cho phép kiểm tra thủ công trong lúc polling và hiển thị đếm ngược 30 giây', async () => {
    billingServiceMock.getTransactionByRef
      .mockReturnValueOnce(of(makeTx('PENDING')))
      .mockReturnValueOnce(of(makeTx('PAID')));

    await setup({ ref: 'FF-PM-RESULT1' });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="billing-result-polling-countdown"]')?.textContent).toContain(
      '30',
    );
    const checkNowBtn = el.querySelector(
      '[data-testid="billing-result-check-now-btn"]',
    ) as HTMLButtonElement;
    expect(checkNowBtn).toBeTruthy();

    checkNowBtn.click();
    fixture.detectChanges();

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledTimes(2);
    expect(el.querySelector('[data-testid="billing-result-paid"]')).toBeTruthy();
  });

  it('dùng role="status" trung tính cho CANCELLED và giữ plan query param khi Thử thanh toán lại', async () => {
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('CANCELLED')));

    await setup({ ref: 'FF-PM-RESULT1' });

    const el = fixture.nativeElement as HTMLElement;
    const panel = el.querySelector('[data-testid="billing-result-unsuccessful"]');
    expect(panel?.getAttribute('role')).toBe('status');
    const recheckout = el.querySelector(
      '[data-testid="billing-result-recheckout-link"]',
    ) as HTMLAnchorElement;
    expect(recheckout?.getAttribute('href')).toContain('/checkout?plan=PREMIUM_MONTHLY');
  });

  it('hiển thị số tiền formatVnd, hạn dùng Premium mới và nút sao chép mã đơn khi PAID', async () => {
    authServiceMock.currentUser.set({
      id: 'u-1',
      email: 'a@b.c',
      fullName: 'A',
      role: 'learner',
      tier: 'PREMIUM',
      premiumExpiresAt: '2026-12-27T10:05:00Z',
      createdAt: '2026-01-01T00:00:00Z',
    });
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('PAID')));

    await setup({ ref: 'FF-PM-RESULT1' });

    const el = fixture.nativeElement as HTMLElement;
    const paidCard = el.querySelector('[data-testid="billing-result-paid"]');
    expect(paidCard?.textContent).toContain('99.000đ');
    expect(paidCard?.textContent).not.toMatch(/payos/i);
    expect(el.querySelector('[data-testid="billing-result-premium-expiry"]')?.textContent).toContain(
      '27/12/2026',
    );
    expect(el.querySelector('[data-testid="billing-result-copy-ref-btn"]')).toBeTruthy();
  });

  it('phân biệt rõ trạng thái EXPIRED với role="alert" và thông điệp hết hạn 15 phút', async () => {
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('EXPIRED')));

    await setup({ ref: 'FF-PM-RESULT1' });

    const el = fixture.nativeElement as HTMLElement;
    const panel = el.querySelector('[data-testid="billing-result-unsuccessful"]');
    expect(panel?.getAttribute('role')).toBe('alert');
    expect(panel?.textContent).toContain('Giao dịch đã hết hạn');
    expect(panel?.textContent).toContain('15 phút');
  });
});
