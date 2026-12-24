import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Subscription } from 'rxjs';
import { DatePipe, DecimalPipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  CreditCard,
  Eye,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  Search,
  ShieldCheck,
  XCircle,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { AppToastService } from '@core/services/app-toast.service';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { DrawerModule } from 'primeng/drawer';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import {
  AdminBillingService,
  AdminBillingSummaryDTO,
  AdminBillingTransactionDTO,
} from '../../data/admin-billing.service';

interface FilterOption {
  label: string;
  value: string;
}

const METHOD_LABELS: Record<string, string> = {
  VIETQR: 'VietQR',
};

@Component({
  selector: 'app-admin-billing-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CheckCircle2,
        Clock,
        CreditCard,
        Eye,
        RefreshCw,
        Search,
        ShieldCheck,
        XCircle,
      }),
    },
  ],
  imports: [
    DatePipe,
    DecimalPipe,
    FormsModule,
    ReactiveFormsModule,
    LucideAngularModule,
    ButtonModule,
    DialogModule,
    DrawerModule,
    InputTextModule,
    SelectModule,
    TableModule,
    TagModule,
    TextareaModule,
    PageHeaderComponent,
  ],
  styleUrl: '../../styles/admin-page.scss',
  templateUrl: './admin-billing-panel.component.html',
})
export class AdminBillingPanelComponent implements OnInit {
  private readonly adminBillingService = inject(AdminBillingService);
  private readonly fb = inject(FormBuilder);
  private readonly appToast = inject(AppToastService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly destroyRef = inject(DestroyRef);

  readonly loading = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly transactions = signal<AdminBillingTransactionDTO[]>([]);
  readonly total = signal<number>(0);
  readonly summary = signal<AdminBillingSummaryDTO | null>(null);
  readonly supportedMethods = signal<string[]>([]);

  readonly statusFilter = signal<string>('ALL');
  readonly methodFilter = signal<string>('ALL');
  readonly searchQuery = signal<string>('');
  readonly dateFrom = signal<string>('');
  readonly dateTo = signal<string>('');

  readonly detailTx = signal<AdminBillingTransactionDTO | null>(null);
  readonly selectedTx = signal<AdminBillingTransactionDTO | null>(null);
  readonly reconcileDialogVisible = computed<boolean>(() => this.selectedTx() !== null);
  readonly reconciling = signal<boolean>(false);
  readonly reconcileError = signal<string | null>(null);

  readonly statusOptions: FilterOption[] = [
    { label: 'Tất cả trạng thái', value: 'ALL' },
    { label: 'Đang chờ (PENDING)', value: 'PENDING' },
    { label: 'Đã thanh toán (PAID)', value: 'PAID' },
    { label: 'Hết hạn (EXPIRED)', value: 'EXPIRED' },
    { label: 'Thất bại (FAILED)', value: 'FAILED' },
    { label: 'Đã hủy (CANCELLED)', value: 'CANCELLED' },
  ];

  readonly methodOptions = computed<FilterOption[]>(() => [
    { label: 'Tất cả phương thức', value: 'ALL' },
    ...this.supportedMethods().map((m) => ({
      label: METHOD_LABELS[m] ?? m,
      value: m,
    })),
  ]);

  readonly reconcileForm = this.fb.nonNullable.group({
    bank_ref_code: ['', [Validators.required, Validators.minLength(3), Validators.maxLength(100)]],
    reason: ['', [Validators.required, Validators.minLength(5), Validators.maxLength(500)]],
  });

  ngOnInit(): void {
    this.loadTransactions();
  }

  private listRequest?: Subscription;
  readonly offset = signal(0);
  readonly pageSize = 50;

  loadTransactions(offset = 0): void {
    this.listRequest?.unsubscribe();
    this.loading.set(true);
    this.errorMessage.set(null);

    this.listRequest = this.adminBillingService
      .listTransactions({
        status: this.statusFilter(),
        payment_method: this.methodFilter(),
        search: this.searchQuery(),
        created_from: this.dateFrom() ? new Date(`${this.dateFrom()}T00:00:00`).toISOString() : undefined,
        created_to: this.dateTo() ? this.endOfDayIso(this.dateTo()) : undefined,
        limit: this.pageSize,
        offset,
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.offset.set(offset);
          this.transactions.set(res.items);
          this.total.set(res.total);
          this.summary.set(res.summary);
          if (res.supported_methods) {
            this.supportedMethods.set(res.supported_methods);
          }
          this.loading.set(false);
        },
        error: (err: unknown) => {
          this.loading.set(false);
          if (err instanceof HttpErrorResponse && err.status === 403) {
            this.errorMessage.set('Bạn không có quyền ADMIN để xem danh sách giao dịch thanh toán.');
            return;
          }
          this.errorMessage.set('Không thể tải danh sách giao dịch thanh toán. Vui lòng thử lại.');
        },
      });
  }

  onStatusFilterChange(value: string): void {
    this.statusFilter.set(value || 'ALL');
    this.loadTransactions();
  }

  onDateChange(which: 'from' | 'to', value: string): void {
    (which === 'from' ? this.dateFrom : this.dateTo).set(value || '');
    this.loadTransactions();
  }

  private endOfDayIso(day: string): string {
    // `created_to` is exclusive: use the start of the following local day.
    const d = new Date(`${day}T00:00:00`);
    d.setDate(d.getDate() + 1);
    return d.toISOString();
  }

  onMethodFilterChange(value: string): void {
    this.methodFilter.set(value || 'ALL');
    this.loadTransactions();
  }

  canReconcile(tx: AdminBillingTransactionDTO): boolean {
    const st = (tx.status || '').toUpperCase();
    return st === 'PENDING' || st === 'EXPIRED' || st === 'FAILED' || st === 'CANCELLED';
  }

  isTerminalRecovery(tx: AdminBillingTransactionDTO): boolean {
    const st = (tx.status || '').toUpperCase();
    return st === 'FAILED' || st === 'CANCELLED';
  }

  openDetailDrawer(tx: AdminBillingTransactionDTO): void {
    this.detailTx.set(tx);
  }

  closeDetailDrawer(): void {
    this.detailTx.set(null);
  }

  openReconcileDialog(tx: AdminBillingTransactionDTO): void {
    this.selectedTx.set(tx);
    this.reconcileError.set(null);
    this.reconcileForm.reset({ bank_ref_code: '', reason: '' });
  }

  closeReconcileDialog(): void {
    this.selectedTx.set(null);
    this.reconcileError.set(null);
  }

  onDialogVisibleChange(visible: boolean): void {
    if (!visible) {
      this.closeReconcileDialog();
    }
  }

  submitReconcile(): void {
    const tx = this.selectedTx();
    if (!tx || this.reconcileForm.invalid || this.reconciling()) {
      this.reconcileForm.markAllAsTouched();
      return;
    }

    const { bank_ref_code, reason } = this.reconcileForm.getRawValue();
    const trimmedBankRef = bank_ref_code.trim();
    const trimmedReason = reason.trim();

    const executeReconcile = (): void => {
      this.reconciling.set(true);
      this.reconcileError.set(null);

      this.adminBillingService
        .reconcileTransaction(tx.id, {
          bank_ref_code: trimmedBankRef,
          reason: trimmedReason,
        })
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe({
          next: () => {
            this.reconciling.set(false);
            this.closeReconcileDialog();
            this.appToast.success(
              'Đối soát thành công',
              `Giao dịch ${tx.transaction_ref} đã được xác nhận PAID và nâng cấp Premium cho người học.`,
              { life: 4500 },
            );
            this.loadTransactions();
          },
          error: (err: unknown) => {
            this.reconciling.set(false);
            if (err instanceof HttpErrorResponse) {
              const payload = err.error as { detail?: unknown; message?: unknown } | null;
              const msg =
                (typeof payload?.detail === 'string' && payload.detail) ||
                (typeof payload?.message === 'string' && payload.message) ||
                'Không thể đối soát giao dịch này.';
              this.reconcileError.set(msg);
              return;
            }
            this.reconcileError.set('Không thể đối soát giao dịch này. Vui lòng thử lại.');
          },
        });
    };

    if (this.confirmationService) {
      const terminalNote = this.isTerminalRecovery(tx)
        ? ` CẢNH BÁO: Giao dịch đang ở trạng thái ${tx.status} (khôi phục trạng thái kết thúc).`
        : '';
      this.confirmationService.confirm({
        header: this.isTerminalRecovery(tx)
          ? 'Xác nhận khôi phục giao dịch kết thúc?'
          : 'Xác nhận đối soát giao dịch?',
        message: `Xác nhận giao dịch ${tx.transaction_ref} (mã sao kê ${trimmedBankRef}) chuyển sang trạng thái PAID và nâng cấp Premium cho người học?${terminalNote}`,
        acceptLabel: 'Xác nhận đối soát',
        rejectLabel: 'Kiểm tra lại',
        acceptButtonStyleClass: 'p-button-primary',
        accept: executeReconcile,
      });
      return;
    }

    executeReconcile();
  }

  submitGatewayReconcile(): void {
    const tx = this.selectedTx();
    if (!tx || this.reconcileForm.controls.reason.invalid || this.reconciling()) {
      this.reconcileForm.controls.reason.markAsTouched();
      return;
    }
    this.reconciling.set(true);
    this.reconcileError.set(null);
    this.adminBillingService
      .reconcileViaGateway(tx.id, { reason: this.reconcileForm.controls.reason.value.trim() })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.reconciling.set(false);
          if (res.outcome === 'SETTLED' || res.outcome === 'SYNCED') {
            this.closeReconcileDialog();
            this.appToast.success(
              'Đã đồng bộ với cổng thanh toán',
              `Giao dịch ${tx.transaction_ref}: cổng báo ${res.gateway_status}.`,
              { life: 4500 },
            );
            this.loadTransactions();
            return;
          }
          this.reconcileError.set(
            res.outcome === 'UNSUPPORTED'
              ? (res.message ?? 'Cổng này chưa hỗ trợ tra cứu tự động; hãy đối soát thủ công.')
              : `Cổng thanh toán vẫn báo ${res.gateway_status}; chưa có thay đổi.`,
          );
        },
        error: (err: unknown) => {
          this.reconciling.set(false);
          const detail =
            err instanceof HttpErrorResponse && typeof err.error?.detail === 'string'
              ? err.error.detail
              : 'Không thể tra cứu cổng thanh toán. Vui lòng thử lại.';
          this.reconcileError.set(detail);
        },
      });
  }

  statusLabel(status: string): string {
    switch ((status || '').toUpperCase()) {
      case 'PAID':
      case 'COMPLETED':
        return 'Đã thanh toán';
      case 'PENDING':
        return 'Đang chờ';
      case 'EXPIRED':
        return 'Hết hạn';
      case 'FAILED':
        return 'Thất bại';
      case 'CANCELLED':
        return 'Đã hủy';
      case 'REFUNDED':
        return 'Hoàn tiền';
      default:
        return status;
    }
  }

  statusSeverity(
    status: string,
  ): 'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast' {
    switch ((status || '').toUpperCase()) {
      case 'PAID':
      case 'COMPLETED':
        return 'success';
      case 'PENDING':
        return 'warn';
      case 'EXPIRED':
      case 'FAILED':
        return 'danger';
      default:
        return 'secondary';
    }
  }
}
