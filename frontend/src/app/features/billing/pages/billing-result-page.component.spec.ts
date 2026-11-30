import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AuthService } from '../../../core/services/auth.service';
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
    refreshSession: ReturnType<typeof vi.fn>;
    checkSession: ReturnType<typeof vi.fn>;
  };

  function makeTx(status: string): PaymentTransactionDTO {
    return {
      id: 'tx-res-1',
      transaction_ref: 'FF-PM-RESULT1',
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VNPAY',
      amount_vnd: 99000,
      currency: 'VND',
      status,
      provider: 'VNPAY',
      checkout_url: 'https://pay.vnpay.vn/vpcpay.html',
      qr_code_url: null,
      qr_code_data: null,
      payment_instructions: null,
      expires_at: '2026-11-27T11:00:00Z',
      webhook_signature_verified: status === 'PAID',
      late_payment_reconciled: false,
      manual_reconciled: false,
      failure_reason: status === 'FAILED' ? 'Mã lỗi ngân hàng 51' : null,
      provider_txn_id: status === 'PAID' ? 'VNP-888' : null,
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
      refreshSession: vi.fn().mockReturnValue(of(true)),
      checkSession: vi.fn().mockReturnValue(of(true)),
    };
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.useRealTimers();
  });

  it('KHÔNG tin vnp_ResponseCode=00 trên URL: nếu backend trả FAILED vẫn hiển thị thất bại', async () => {
    billingServiceMock.getTransactionByRef.mockReturnValue(of(makeTx('FAILED')));

    await setup({ vnp_TxnRef: 'FF-PM-RESULT1', vnp_ResponseCode: '00' });

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledWith('FF-PM-RESULT1');
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="billing-result-paid"]')).toBeNull();
    expect(el.querySelector('[data-testid="billing-result-unsuccessful"]')).toBeTruthy();
    expect(authServiceMock.refreshSession).not.toHaveBeenCalled();
  });

  it('poll mỗi 2.5s khi PENDING cho tới khi backend xác nhận PAID và refresh session', async () => {
    billingServiceMock.getTransactionByRef
      .mockReturnValueOnce(of(makeTx('PENDING')))
      .mockReturnValueOnce(of(makeTx('PAID')));

    await setup({ orderId: 'FF-PM-RESULT1', resultCode: '0' });

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="billing-result-polling"]')).toBeTruthy();

    vi.advanceTimersByTime(2500);
    fixture.detectChanges();

    expect(billingServiceMock.getTransactionByRef).toHaveBeenCalledTimes(2);
    expect(el.querySelector('[data-testid="billing-result-paid"]')).toBeTruthy();
    expect(
      el.querySelector('[data-testid="billing-result-receipt-email-note"]')?.textContent,
    ).toContain('Email xác nhận nâng cấp và biên lai thanh toán');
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

  it('hiển thị missing_ref khi URL không có ref/vnp_TxnRef/orderId', async () => {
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

    await setup({ ref: 'FF-PM-RESULT1', vnp_ResponseCode: '00' });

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
    expect(
      el.querySelector('[data-testid="billing-result-receipt-email-note"]')?.textContent,
    ).toContain('Email xác nhận nâng cấp và biên lai thanh toán');
    expect(authServiceMock.refreshSession).toHaveBeenCalledTimes(1);
  });
});
