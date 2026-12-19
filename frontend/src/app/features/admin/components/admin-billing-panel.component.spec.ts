import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { NoopAnimationsModule } from '@angular/platform-browser/animations';
import { of, throwError } from 'rxjs';
import { ConfirmationService, MessageService } from 'primeng/api';
import {
  AdminBillingService,
  type AdminBillingTransactionListDTO,
} from '../services/admin-billing.service';
import { AdminBillingPanelComponent } from './admin-billing-panel.component';

describe('AdminBillingPanelComponent (UC-27)', () => {
  let fixture: ComponentFixture<AdminBillingPanelComponent>;
  let component: AdminBillingPanelComponent;
  let adminBillingServiceMock: {
    listTransactions: ReturnType<typeof vi.fn>;
    reconcileTransaction: ReturnType<typeof vi.fn>;
    reconcileViaGateway: ReturnType<typeof vi.fn>;
  };
  let messageServiceMock: { add: ReturnType<typeof vi.fn> };

  const mockListResponse: AdminBillingTransactionListDTO = {
    total: 3,
    supported_methods: ['VIETQR'],
    summary: {
      total_paid_vnd: 1089000,
      paid_count: 2,
      pending_count: 1,
      expired_count: 1,
      failed_count: 2,
      cancelled_count: 1,
      late_reconciled_count: 1,
      manual_reconciled_count: 1,
    },
    items: [
      {
        id: 'tx-exp-1',
        transaction_ref: 'FF-PM-EXP1',
        plan_code: 'PREMIUM_MONTHLY',
        payment_method: 'VIETQR',
        amount_vnd: 99000,
        currency: 'VND',
        status: 'EXPIRED',
        provider: 'PAYOS',
        checkout_url: null,
        qr_code_url: null,
        qr_code_data: null,
        payment_instructions: null,
        expires_at: '2026-11-27T09:15:00Z',
        webhook_signature_verified: false,
        late_payment_reconciled: false,
        manual_reconciled: false,
        failure_reason: null,
        provider_txn_id: null,
        paid_at: null,
        created_at: '2026-11-27T09:00:00Z',
        user_id: 'user-1',
        user_email: 'learner@focusflow.vn',
        user_full_name: 'Nguyễn Văn A',
        provider_order_id: '123456',
        bank_ref_code: null,
        reconciliation_reason: null,
        reconciled_by_admin_id: null,
        reconciled_at: null,
      },
      {
        id: 'tx-paid-2',
        transaction_ref: 'FF-PY-PAID2',
        plan_code: 'PREMIUM_YEARLY',
        payment_method: 'VIETQR',
        amount_vnd: 990000,
        currency: 'VND',
        status: 'PAID',
        provider: 'PAYOS',
        checkout_url: null,
        qr_code_url: null,
        qr_code_data: null,
        payment_instructions: null,
        expires_at: '2026-11-27T08:15:00Z',
        webhook_signature_verified: true,
        late_payment_reconciled: false,
        manual_reconciled: true,
        failure_reason: null,
        provider_txn_id: 'PAYOS-777',
        paid_at: '2026-11-27T08:02:00Z',
        created_at: '2026-11-27T08:00:00Z',
        user_id: 'user-2',
        user_email: 'pro@focusflow.vn',
        user_full_name: 'Trần Thị B',
        provider_order_id: 'ORD-777',
        bank_ref_code: 'FT99887766',
        reconciliation_reason: 'Đối chiếu sao kê thành công',
        reconciled_by_admin_id: 'admin-uuid-1',
        reconciled_at: '2026-11-27T08:05:00Z',
      },
      {
        id: 'tx-failed-3',
        transaction_ref: 'FF-PM-FAIL3',
        plan_code: 'PREMIUM_MONTHLY',
        payment_method: 'VIETQR',
        amount_vnd: 99000,
        currency: 'VND',
        status: 'FAILED',
        provider: 'PAYOS',
        checkout_url: null,
        qr_code_url: null,
        qr_code_data: null,
        payment_instructions: null,
        expires_at: '2026-11-27T07:15:00Z',
        webhook_signature_verified: false,
        late_payment_reconciled: false,
        manual_reconciled: false,
        failure_reason: 'Gateway timeout',
        provider_txn_id: null,
        paid_at: null,
        created_at: '2026-11-27T07:00:00Z',
        user_id: 'user-3',
        user_email: 'fail@focusflow.vn',
        user_full_name: 'Lê Văn C',
        provider_order_id: 'ORD-333',
        bank_ref_code: null,
        reconciliation_reason: null,
        reconciled_by_admin_id: null,
        reconciled_at: null,
      },
    ],
  };

  beforeEach(async () => {
    adminBillingServiceMock = {
      listTransactions: vi.fn().mockReturnValue(of(mockListResponse)),
      reconcileTransaction: vi.fn().mockReturnValue(
        of({
          ...mockListResponse.items[0],
          status: 'PAID',
          manual_reconciled: true,
        }),
      ),
      reconcileViaGateway: vi.fn().mockReturnValue(
        of({
          outcome: 'SETTLED',
          gateway_status: 'PAID',
          message: null,
          transaction: { ...mockListResponse.items[0], status: 'PAID' },
        }),
      ),
    };
    messageServiceMock = { add: vi.fn() };

    await TestBed.configureTestingModule({
      imports: [AdminBillingPanelComponent, NoopAnimationsModule],
      providers: [
        { provide: AdminBillingService, useValue: adminBillingServiceMock },
        { provide: MessageService, useValue: messageServiceMock },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(AdminBillingPanelComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('tải trang tiếp theo và trở về trang đầu khi đổi bộ lọc', () => {
    component.loadTransactions(50);
    expect(adminBillingServiceMock.listTransactions).toHaveBeenLastCalledWith(
      expect.objectContaining({ offset: 50, status: 'ALL' }),
    );
    component.onStatusFilterChange('PENDING');
    expect(adminBillingServiceMock.listTransactions).toHaveBeenLastCalledWith(
      expect.objectContaining({ offset: 0, status: 'PENDING' }),
    );
  });

  it('hiển thị đầy đủ KPI doanh thu (gồm failed & cancelled), dynamic methodOptions và nút đối soát cho FAILED', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(adminBillingServiceMock.listTransactions).toHaveBeenCalledTimes(1);
    expect(el.querySelector('[data-testid="kpi-total-paid-vnd"]')?.textContent).toContain(
      '1,089,000đ',
    );
    expect(el.querySelector('[data-testid="kpi-paid-count"]')?.textContent?.trim()).toBe('2');
    expect(el.querySelector('[data-testid="kpi-expired-count"]')?.textContent?.trim()).toBe('1');
    expect(el.querySelector('[data-testid="kpi-failed-count"]')?.textContent?.trim()).toBe('2');
    expect(el.querySelector('[data-testid="kpi-cancelled-count"]')?.textContent?.trim()).toBe('1');
    expect(component.methodOptions()).toEqual([
      { label: 'Tất cả phương thức', value: 'ALL' },
      { label: 'VietQR (PayOS)', value: 'VIETQR' },
    ]);
    expect(el.querySelector('[data-testid="reconcile-btn-tx-exp-1"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="reconcile-btn-tx-failed-3"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="reconcile-btn-tx-paid-2"]')).toBeNull();
  });

  it('mở Drawer chi tiết giao dịch hiển thị đầy đủ trường đối soát và cổng thanh toán', () => {
    const paidTx = mockListResponse.items[1];
    component.openDetailDrawer(paidTx);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="detail-provider-order-id"]')?.textContent?.trim()).toBe('ORD-777');
    expect(el.querySelector('[data-testid="detail-bank-ref-code"]')?.textContent?.trim()).toBe('FT99887766');
    expect(el.querySelector('[data-testid="detail-reconciliation-reason"]')?.textContent?.trim()).toBe(
      'Đối chiếu sao kê thành công',
    );
    expect(el.querySelector('[data-testid="detail-reconciled-by"]')?.textContent?.trim()).toBe('admin-uuid-1');
  });

  it('hiển thị cảnh báo khôi phục khi đối soát giao dịch FAILED / CANCELLED', () => {
    const failedTx = mockListResponse.items[2];
    expect(component.canReconcile(failedTx)).toBe(true);
    expect(component.isTerminalRecovery(failedTx)).toBe(true);

    component.openReconcileDialog(failedTx);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="reconcile-terminal-warning"]')?.textContent).toContain('FAILED');
  });

  it('gửi bộ lọc status, payment_method và search khi Admin thay đổi', () => {
    component.onStatusFilterChange('EXPIRED');
    expect(adminBillingServiceMock.listTransactions).toHaveBeenLastCalledWith(
      expect.objectContaining({ status: 'EXPIRED', payment_method: 'ALL' }),
    );

    component.onMethodFilterChange('VIETQR');
    expect(adminBillingServiceMock.listTransactions).toHaveBeenLastCalledWith(
      expect.objectContaining({ status: 'EXPIRED', payment_method: 'VIETQR' }),
    );
  });

  it('thực hiện đối soát thủ công (UC-27), làm mới bảng và bắn Toast thành công', () => {
    const tx = mockListResponse.items[0];
    component.openReconcileDialog(tx);
    expect(component.reconcileDialogVisible()).toBe(true);

    component.reconcileForm.setValue({
      bank_ref_code: 'FT2633100192837',
      reason: 'Đã kiểm tra sao kê MB Bank khớp số tiền 99.000đ',
    });
    component.submitReconcile();

    expect(adminBillingServiceMock.reconcileTransaction).toHaveBeenCalledWith('tx-exp-1', {
      bank_ref_code: 'FT2633100192837',
      reason: 'Đã kiểm tra sao kê MB Bank khớp số tiền 99.000đ',
    });
    expect(component.reconcileDialogVisible()).toBe(false);
    expect(messageServiceMock.add).toHaveBeenCalledWith(
      expect.objectContaining({ severity: 'success', summary: 'Đối soát thành công' }),
    );
    expect(adminBillingServiceMock.listTransactions).toHaveBeenCalledTimes(2);
  });

  it('hiển thị thông báo lỗi 403 khi backend từ chối quyền', () => {
    adminBillingServiceMock.listTransactions.mockReturnValueOnce(
      throwError(() => new HttpErrorResponse({ status: 403, statusText: 'Forbidden' })),
    );

    component.loadTransactions();
    fixture.detectChanges();

    const err = fixture.nativeElement.querySelector('[data-testid="admin-billing-error"]');
    expect(err).toBeTruthy();
    expect(err?.textContent).toContain('không có quyền ADMIN');
  });

  it('hiển thị hộp thoại xác nhận qua ConfirmationService trước khi đối soát giao dịch', async () => {
    const confirmMock = {
      confirm: vi.fn(),
    };

    TestBed.resetTestingModule();
    await TestBed.configureTestingModule({
      imports: [AdminBillingPanelComponent, NoopAnimationsModule],
      providers: [
        { provide: AdminBillingService, useValue: adminBillingServiceMock },
        { provide: MessageService, useValue: messageServiceMock },
        { provide: ConfirmationService, useValue: confirmMock },
      ],
    }).compileComponents();

    const localFixture = TestBed.createComponent(AdminBillingPanelComponent);
    const localComp = localFixture.componentInstance;
    localFixture.detectChanges();

    const tx = mockListResponse.items[0];
    localComp.openReconcileDialog(tx);
    localComp.reconcileForm.setValue({
      bank_ref_code: 'FT2633100192837',
      reason: 'Đã kiểm tra sao kê MB Bank khớp số tiền 99.000đ',
    });

    localComp.submitReconcile();
    expect(adminBillingServiceMock.reconcileTransaction).not.toHaveBeenCalled();
    expect(confirmMock.confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        header: 'Xác nhận đối soát giao dịch?',
        acceptButtonStyleClass: 'p-button-primary',
        message: expect.stringContaining('FF-PM-EXP1'),
      }),
    );

    const callArg = confirmMock.confirm.mock.calls[0][0] as { accept?: () => void };
    callArg.accept?.();
    expect(adminBillingServiceMock.reconcileTransaction).toHaveBeenCalledWith('tx-exp-1', {
      bank_ref_code: 'FT2633100192837',
      reason: 'Đã kiểm tra sao kê MB Bank khớp số tiền 99.000đ',
    });
  });

  it('gửi bộ lọc khoảng ngày created_from/created_to (UC-27)', () => {
    component.onDateChange('from', '2026-11-01');
    component.onDateChange('to', '2026-11-30');
    const last = adminBillingServiceMock.listTransactions.mock.calls.at(-1)?.[0];
    expect(last.created_from).toBe(new Date('2026-11-01T00:00:00').toISOString());
    expect(last.created_to).toBe(new Date('2026-12-01T00:00:00').toISOString());
  });

  it('đối soát qua cổng thanh toán: chỉ cần lý do, đóng hộp thoại khi SETTLED', () => {
    component.openReconcileDialog(mockListResponse.items[0]);
    component.reconcileForm.patchValue({ reason: 'Người học báo đã chuyển khoản' });
    component.submitGatewayReconcile();
    expect(adminBillingServiceMock.reconcileViaGateway).toHaveBeenCalledWith('tx-exp-1', {
      reason: 'Người học báo đã chuyển khoản',
    });
    expect(component.reconcileDialogVisible()).toBe(false);
  });

  it('giữ hộp thoại và báo khi cổng vẫn PENDING', () => {
    adminBillingServiceMock.reconcileViaGateway.mockReturnValue(
      of({
        outcome: 'UNCHANGED',
        gateway_status: 'PENDING',
        message: null,
        transaction: mockListResponse.items[0],
      }),
    );
    component.openReconcileDialog(mockListResponse.items[0]);
    component.reconcileForm.patchValue({ reason: 'Người học báo đã chuyển khoản' });
    component.submitGatewayReconcile();
    expect(component.reconcileDialogVisible()).toBe(true);
    expect(component.reconcileError()).toContain('PENDING');
  });
});
