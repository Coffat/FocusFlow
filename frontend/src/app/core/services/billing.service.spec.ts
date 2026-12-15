import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { firstValueFrom } from 'rxjs';
import {
  BillingService,
  type BillingConfigResponseDTO,
  type CheckoutResponseDTO,
  type PaymentTransactionDTO,
} from './billing.service';

describe('BillingService (PayOS VietQR Billing)', () => {
  let service: BillingService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [BillingService, provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(BillingService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('getBillingConfig gọi GET /api/v1/account/billing/config với withCredentials', async () => {
    const mockConfig: BillingConfigResponseDTO = {
      release_mode: 'PAID_ENABLED',
      checkout_enabled: true,
      mock_confirm_enabled: false,
      provider: 'PAYOS',
      status_message: 'Cổng thanh toán đang hoạt động.',
      available_methods: [
        {
          method: 'VIETQR',
          provider: 'PAYOS',
          enabled: true,
          display_name: 'VietQR',
          description: 'Chuyển khoản ngân hàng 24/7',
          is_mock: false,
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
      ],
    };

    const promise = firstValueFrom(service.getBillingConfig());
    const req = httpMock.expectOne('/api/v1/account/billing/config');
    expect(req.request.method).toBe('GET');
    expect(req.request.withCredentials).toBe(true);
    req.flush(mockConfig);

    const res = await promise;
    expect(res).toEqual(mockConfig);
  });

  it('createCheckout mặc định payment_method=VIETQR cho cả gói tháng và gói năm với withCredentials', async () => {
    const mockRes: CheckoutResponseDTO = {
      transaction_id: 'tx-1',
      transaction_ref: 'FF-2026-001',
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VIETQR',
      amount_vnd: 99000,
      currency: 'VND',
      status: 'PENDING',
      provider: 'PAYOS',
      gateway_provider: 'PAYOS',
      checkout_url: 'https://pay.payos.vn/web/tx-1',
      qr_code_url: 'https://img.vietqr.io/image/970422-123456-compact2.png',
      qr_code_data: '000201010212',
      payment_instructions: {
        bank_bin: '970422',
        bank_name: 'MB Bank',
        bank_account_number: '123456',
        bank_account_name: 'FOCUSFLOW',
        transfer_content: 'FF PM 001',
        deeplink: null,
      },
      expires_at: '2026-11-27T16:00:00Z',
      is_mock_provider: false,
      reused_pending: false,
    };

    const defaultPromise = firstValueFrom(service.createCheckout('PREMIUM_MONTHLY'));
    const defaultReq = httpMock.expectOne('/api/v1/account/billing/checkout');
    expect(defaultReq.request.method).toBe('POST');
    expect(defaultReq.request.withCredentials).toBe(true);
    expect(defaultReq.request.body).toEqual({
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VIETQR',
    });
    defaultReq.flush(mockRes);
    expect(await defaultPromise).toEqual(mockRes);

    const yearlyPromise = firstValueFrom(service.createCheckout('PREMIUM_YEARLY', 'VIETQR'));
    const yearlyReq = httpMock.expectOne('/api/v1/account/billing/checkout');
    expect(yearlyReq.request.body).toEqual({
      plan_code: 'PREMIUM_YEARLY',
      payment_method: 'VIETQR',
    });
    yearlyReq.flush({ ...mockRes, plan_code: 'PREMIUM_YEARLY', payment_method: 'VIETQR' });
    const yearlyRes = await yearlyPromise;
    expect(yearlyRes.payment_method).toBe('VIETQR');
    expect(yearlyRes.plan_code).toBe('PREMIUM_YEARLY');
  });

  it('listTransactions, getTransaction, getTransactionByRef, cancelTransaction gọi đúng endpoint với withCredentials', async () => {
    const sampleTx: PaymentTransactionDTO = {
      id: 'tx-1',
      transaction_ref: 'FF-2026-001',
      plan_code: 'PREMIUM_MONTHLY',
      payment_method: 'VIETQR',
      amount_vnd: 99000,
      currency: 'VND',
      status: 'PENDING',
      provider: 'PAYOS',
      checkout_url: 'https://pay.payos.vn/web/tx-1',
      qr_code_url: null,
      qr_code_data: null,
      payment_instructions: null,
      expires_at: '2026-11-27T16:00:00Z',
      webhook_signature_verified: false,
      late_payment_reconciled: false,
      manual_reconciled: false,
      failure_reason: null,
      provider_txn_id: null,
      paid_at: null,
      created_at: '2026-11-27T15:45:00Z',
    };

    const listPromise = firstValueFrom(service.listTransactions());
    const listReq = httpMock.expectOne('/api/v1/account/billing/transactions');
    expect(listReq.request.method).toBe('GET');
    expect(listReq.request.withCredentials).toBe(true);
    listReq.flush([sampleTx]);
    expect(await listPromise).toEqual([sampleTx]);

    const byIdPromise = firstValueFrom(service.getTransaction('tx-1'));
    const byIdReq = httpMock.expectOne('/api/v1/account/billing/transactions/tx-1');
    expect(byIdReq.request.method).toBe('GET');
    expect(byIdReq.request.withCredentials).toBe(true);
    byIdReq.flush(sampleTx);
    expect(await byIdPromise).toEqual(sampleTx);

    const byRefPromise = firstValueFrom(service.getTransactionByRef('FF-2026-001'));
    const byRefReq = httpMock.expectOne('/api/v1/account/billing/transactions/by-ref/FF-2026-001');
    expect(byRefReq.request.method).toBe('GET');
    expect(byRefReq.request.withCredentials).toBe(true);
    byRefReq.flush(sampleTx);
    expect(await byRefPromise).toEqual(sampleTx);

    const cancelPromise = firstValueFrom(service.cancelTransaction('tx-1'));
    const cancelReq = httpMock.expectOne('/api/v1/account/billing/transactions/tx-1/cancel');
    expect(cancelReq.request.method).toBe('POST');
    expect(cancelReq.request.withCredentials).toBe(true);
    cancelReq.flush({ ...sampleTx, status: 'CANCELLED' });
    expect((await cancelPromise).status).toBe('CANCELLED');
  });
});
