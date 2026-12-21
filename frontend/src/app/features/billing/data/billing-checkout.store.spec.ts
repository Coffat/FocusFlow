import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { of, throwError } from 'rxjs';
import { AuthService } from '../../../core/services/auth.service';
import {
  BillingService,
  type BillingConfigResponseDTO,
  type CheckoutResponseDTO,
  type PaymentTransactionDTO,
} from '../../../core/services/billing.service';
import { BillingCheckoutStore } from './billing-checkout.store';

describe('BillingCheckoutStore', () => {
  let store: BillingCheckoutStore;
  let billingServiceMock: {
    getBillingConfig: ReturnType<typeof vi.fn>;
    createCheckout: ReturnType<typeof vi.fn>;
    getTransaction: ReturnType<typeof vi.fn>;
    cancelTransaction: ReturnType<typeof vi.fn>;
  };
  let authServiceMock: {
    refreshSession: ReturnType<typeof vi.fn>;
    checkSession: ReturnType<typeof vi.fn>;
  };

  const payosConfig: BillingConfigResponseDTO = {
    release_mode: 'PAID_ENABLED',
    checkout_enabled: true,
    provider: 'PAYOS',
    status_message: 'Cổng thanh toán PayOS sẵn sàng',
    available_methods: [
      {
        method: 'VIETQR',
        provider: 'PAYOS',
        enabled: true,
        display_name: 'VietQR (PayOS)',
        description: 'Chuyển khoản ngân hàng 24/7',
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

  function makePendingCheckout(expiresInSec: number): CheckoutResponseDTO {
    return {
      transaction_id: 'tx-100',
      transaction_ref: 'FF-PM-100',
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VIETQR',
      amount_vnd: 99000,
      currency: 'VND',
      status: 'PENDING',
      provider: 'PAYOS',
      gateway_provider: 'PAYOS',
      checkout_url: 'https://pay.payos.vn/web/100',
      qr_code_url: 'https://img.vietqr.io/image/970422-11223344-compact2.png',
      qr_code_data: '000201010212',
      payment_instructions: {
        bank_bin: '970422',
        bank_name: 'MB Bank',
        bank_account_number: '11223344',
        bank_account_name: 'FOCUSFLOW EDU',
        transfer_content: 'FF PM 100',
        deeplink: null,
      },
      expires_at: new Date(Date.now() + expiresInSec * 1000).toISOString(),
      reused_pending: false,
    };
  }

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-27T10:00:00Z'));

    billingServiceMock = {
      getBillingConfig: vi.fn().mockReturnValue(of(payosConfig)),
      createCheckout: vi.fn(),
      getTransaction: vi.fn(),
      cancelTransaction: vi.fn(),
    };

    authServiceMock = {
      refreshSession: vi.fn().mockReturnValue(of(true)),
      checkSession: vi.fn().mockReturnValue(of(true)),
    };

    TestBed.configureTestingModule({
      providers: [
        BillingCheckoutStore,
        { provide: BillingService, useValue: billingServiceMock },
        { provide: AuthService, useValue: authServiceMock },
      ],
    });
    store = TestBed.inject(BillingCheckoutStore);
  });

  it('chọn gói còn mở bán và không tạo checkout khi tất cả gói ngừng bán', () => {
    billingServiceMock.getBillingConfig.mockReturnValue(of({ ...payosConfig, plans: [payosConfig.plans[1]] }));
    store.loadConfig('PREMIUM_MONTHLY');
    expect(store.selectedPlan()).toBe('PREMIUM_YEARLY');
    billingServiceMock.getBillingConfig.mockReturnValue(of({ ...payosConfig, plans: [] }));
    store.loadConfig();
    store.createOrRefreshCheckout();
    expect(billingServiceMock.createCheckout).not.toHaveBeenCalled();
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.useRealTimers();
  });

  it('loads PayOS VietQR config, selects preferred plan, and marks selection changed when plan changes', () => {
    store.loadConfig('PREMIUM_YEARLY');

    expect(store.selectedPlan()).toBe('PREMIUM_YEARLY');
    expect(store.selectedMethod()).toBe('VIETQR');
    expect(store.selectedMethodInfo()?.enabled).toBe(true);

    store.selectPlan('PREMIUM_MONTHLY');
    expect(store.selectedPlan()).toBe('PREMIUM_MONTHLY');
  });

  it('computes remainingSeconds from timestamp, polls every 4s, and refreshes session when status becomes PAID', () => {
    store.loadConfig();
    const pendingTx = makePendingCheckout(600);
    billingServiceMock.createCheckout.mockReturnValue(of(pendingTx));

    const paidDto: PaymentTransactionDTO = {
      id: 'tx-100',
      transaction_ref: 'FF-PM-100',
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VIETQR',
      amount_vnd: 99000,
      currency: 'VND',
      status: 'PAID',
      provider: 'PAYOS',
      checkout_url: 'https://pay.payos.vn/web/100',
      qr_code_url: null,
      qr_code_data: null,
      payment_instructions: null,
      expires_at: pendingTx.expires_at,
      webhook_signature_verified: true,
      late_payment_reconciled: false,
      manual_reconciled: false,
      failure_reason: null,
      provider_txn_id: 'PAYOS-999',
      paid_at: '2026-11-27T10:00:04Z',
      created_at: '2026-11-27T10:00:00Z',
    };
    billingServiceMock.getTransaction.mockReturnValue(of(paidDto));

    store.createOrRefreshCheckout();
    expect(store.remainingSeconds()).toBe(600);
    expect(store.formattedCountdown()).toBe('10:00');

    vi.advanceTimersByTime(4000);

    expect(billingServiceMock.getTransaction).toHaveBeenCalledTimes(1);
    expect(billingServiceMock.getTransaction).toHaveBeenCalledWith('tx-100');
    expect(store.isPaid()).toBe(true);
    expect(store.remainingSeconds()).toBe(0);
    expect(authServiceMock.refreshSession).toHaveBeenCalledTimes(1);

    // Polling must stop after leaving PENDING
    vi.advanceTimersByTime(12000);
    expect(billingServiceMock.getTransaction).toHaveBeenCalledTimes(1);
  });

  it('stops polling and transitions to EXPIRED when timestamp countdown reaches 0', () => {
    store.loadConfig();
    const shortTx = makePendingCheckout(3);
    billingServiceMock.createCheckout.mockReturnValue(of(shortTx));

    store.createOrRefreshCheckout();
    expect(store.remainingSeconds()).toBe(3);

    vi.advanceTimersByTime(3000);
    expect(store.remainingSeconds()).toBe(0);
    expect(store.activeTransaction()?.status).toBe('EXPIRED');

    vi.advanceTimersByTime(8000);
    expect(billingServiceMock.getTransaction).not.toHaveBeenCalled();
  });

  it('cancels active PENDING transaction and stops polling', () => {
    store.loadConfig();
    const pendingTx = makePendingCheckout(900);
    billingServiceMock.createCheckout.mockReturnValue(of(pendingTx));
    billingServiceMock.cancelTransaction.mockReturnValue(
      of({
        id: 'tx-100',
        transaction_ref: 'FF-PM-100',
        plan_code: 'PREMIUM_MONTHLY',
        payment_method: 'VIETQR',
        amount_vnd: 99000,
        currency: 'VND',
        status: 'CANCELLED',
        provider: 'PAYOS',
        checkout_url: pendingTx.checkout_url,
        qr_code_url: null,
        qr_code_data: null,
        payment_instructions: null,
        expires_at: pendingTx.expires_at,
        webhook_signature_verified: false,
        late_payment_reconciled: false,
        manual_reconciled: false,
        failure_reason: null,
        provider_txn_id: null,
        paid_at: null,
        created_at: '2026-11-27T10:00:00Z',
      }),
    );

    store.createOrRefreshCheckout();
    store.cancelActiveTransaction();

    expect(billingServiceMock.cancelTransaction).toHaveBeenCalledWith('tx-100');
    expect(store.activeTransaction()?.status).toBe('CANCELLED');
    expect(store.remainingSeconds()).toBe(0);

    vi.advanceTimersByTime(8000);
    expect(billingServiceMock.getTransaction).not.toHaveBeenCalled();
  });

  it('normalizes API errors (X-Correlation-ID header, 422 detail[], offline, TimeoutError) and retries last action', () => {
    store.loadConfig();

    const headerErr = new HttpErrorResponse({
      status: 502,
      headers: new HttpHeaders({ 'X-Correlation-ID': 'corr-bill-502' }),
      error: { code: 'PAYMENT_GATEWAY_ERROR', detail: 'Cổng thanh toán tạm gián đoạn.' },
    });
    billingServiceMock.createCheckout.mockReturnValueOnce(throwError(() => headerErr));

    store.createOrRefreshCheckout();
    expect(store.error()).toBe('Cổng thanh toán tạm gián đoạn.');
    expect(store.errorCode()).toBe('PAYMENT_GATEWAY_ERROR');
    expect(store.errorCorrelationId()).toBe('corr-bill-502');

    // Retry last action succeeds
    const pendingTx = makePendingCheckout(900);
    billingServiceMock.createCheckout.mockReturnValueOnce(of(pendingTx));
    store.retryLastAction();
    expect(billingServiceMock.createCheckout).toHaveBeenCalledTimes(2);
    expect(store.error()).toBeNull();
    expect(store.errorCorrelationId()).toBeNull();
    expect(store.activeTransaction()?.transaction_id).toBe('tx-100');

    // 422 detail[] array error
    const err422 = new HttpErrorResponse({
      status: 422,
      error: { detail: [{ msg: 'Value error, Gói dịch vụ không hợp lệ' }] },
    });
    billingServiceMock.cancelTransaction.mockReturnValueOnce(throwError(() => err422));
    store.cancelActiveTransaction();
    expect(store.error()).toBe('Gói dịch vụ không hợp lệ');

    // TimeoutError
    const timeoutErr = new Error('Timeout');
    timeoutErr.name = 'TimeoutError';
    billingServiceMock.cancelTransaction.mockReturnValueOnce(throwError(() => timeoutErr));
    store.cancelActiveTransaction();
    expect(store.errorState()?.isTimeout).toBe(true);
    expect(store.errorCode()).toBe('REQUEST_TIMEOUT');

    // Offline status === 0
    const offlineErr = new HttpErrorResponse({ status: 0 });
    billingServiceMock.getBillingConfig.mockReturnValueOnce(throwError(() => offlineErr));
    store.loadConfig();
    expect(store.errorState()?.isOffline).toBe(true);
    expect(store.errorCode()).toBe('NETWORK_OFFLINE');
  });
});
