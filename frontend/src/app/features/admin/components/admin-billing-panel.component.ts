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
import { AppToastService } from '../../../core/services/app-toast.service';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { DrawerModule } from 'primeng/drawer';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TextareaModule } from 'primeng/textarea';
import {
  AdminBillingService,
  AdminBillingSummaryDTO,
  AdminBillingTransactionDTO,
} from '../services/admin-billing.service';

interface FilterOption {
  label: string;
  value: string;
}

const METHOD_LABELS: Record<string, string> = {
  VIETQR: 'VietQR (PayOS)',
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
  ],
  styleUrl: './admin-page.scss',
  template: `
    <section
      data-testid="admin-billing-panel"
      class="admin-page"
    >
      <!-- Header -->
      <header class="admin-head">
        <div>
          <h1>Thanh toán và đối soát</h1>
          <p>
            Theo dõi doanh thu và đối soát giao dịch đang chờ, hết hạn, thất bại hoặc đã hủy với sao kê ngân hàng.
          </p>
        </div>

        <button
          type="button"
          data-testid="admin-billing-refresh-btn"
          [disabled]="loading()"
          (click)="loadTransactions()"
          class="admin-action admin-action--secondary"
        >
          <lucide-icon name="refresh-cw" [size]="14" aria-hidden="true"></lucide-icon>
          <span>Làm mới</span>
        </button>
      </header>

      <div class="admin-body">
        <!-- Revenue & Status KPI Cards (reflects active filters) -->
        @if (summary(); as s) {
          <div
            data-testid="admin-billing-kpis"
            class="grid grid-cols-2 md:grid-cols-4 gap-3"
          >
            <div class="admin-card !p-4 !bg-[var(--primary-soft)] !border-[rgba(0,82,52,0.28)] space-y-1">
              <span class="text-xs font-medium text-[var(--primary)] block">
                Tổng doanh thu
              </span>
              <div class="text-xl font-bold text-[var(--primary)] font-mono ff-tabular tracking-tight" data-testid="kpi-total-paid-vnd">
                {{ s.total_paid_vnd | number }}đ
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Đã thanh toán
              </span>
              <div class="text-xl font-bold text-[var(--on-surface)] font-mono ff-tabular tracking-tight" data-testid="kpi-paid-count">
                {{ s.paid_count }}
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Đang chờ
              </span>
              <div class="text-xl font-bold text-[var(--warning)] font-mono ff-tabular tracking-tight" data-testid="kpi-pending-count">
                {{ s.pending_count }}
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Hết hạn
              </span>
              <div class="text-xl font-bold text-[var(--error)] font-mono ff-tabular tracking-tight" data-testid="kpi-expired-count">
                {{ s.expired_count }}
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Thất bại
              </span>
              <div class="text-xl font-bold text-[var(--error)] font-mono ff-tabular tracking-tight" data-testid="kpi-failed-count">
                {{ s.failed_count }}
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Đã hủy
              </span>
              <div class="text-xl font-bold text-[var(--on-surface-variant)] font-mono ff-tabular tracking-tight" data-testid="kpi-cancelled-count">
                {{ s.cancelled_count }}
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Thanh toán trễ
              </span>
              <div class="text-xl font-bold text-[var(--on-surface)] font-mono ff-tabular tracking-tight" data-testid="kpi-late-reconciled-count">
                {{ s.late_reconciled_count }}
              </div>
            </div>

            <div class="admin-card !p-4 space-y-1">
              <span class="text-xs font-medium text-[var(--on-surface-variant)] block">
                Đối soát thủ công
              </span>
              <div class="text-xl font-bold text-[var(--on-surface)] font-mono ff-tabular tracking-tight" data-testid="kpi-manual-reconciled-count">
                {{ s.manual_reconciled_count }}
              </div>
            </div>
          </div>
        }

        <!-- Quick-filter pills & detail filter grid -->
        <div class="admin-card--muted space-y-4">
          <div class="flex flex-wrap gap-2" aria-label="Lọc nhanh giao dịch">
            <button type="button" class="filter-pill" [attr.aria-pressed]="statusFilter() === 'ALL'" (click)="onStatusFilterChange('ALL')">
              Tất cả giao dịch
            </button>
            <button type="button" class="filter-pill" [attr.aria-pressed]="statusFilter() === 'PENDING'" (click)="onStatusFilterChange('PENDING')">
              Chờ thanh toán
            </button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 items-end">
            <div class="space-y-1.5">
              <label for="admin-billing-status-filter" class="block text-xs font-semibold text-[var(--on-surface-variant)]">
                Trạng thái
              </label>
              <p-select
                inputId="admin-billing-status-filter"
                data-testid="admin-billing-status-filter"
                [options]="statusOptions"
                optionLabel="label"
                optionValue="value"
                [ngModel]="statusFilter()"
                (ngModelChange)="onStatusFilterChange($event)"
                styleClass="w-full"
              />
            </div>

            <div class="space-y-1.5">
              <label for="admin-billing-method-filter" class="block text-xs font-semibold text-[var(--on-surface-variant)]">
                Phương thức
              </label>
              <p-select
                inputId="admin-billing-method-filter"
                data-testid="admin-billing-method-filter"
                [options]="methodOptions()"
                optionLabel="label"
                optionValue="value"
                [ngModel]="methodFilter()"
                (ngModelChange)="onMethodFilterChange($event)"
                styleClass="w-full"
              />
            </div>

            <div class="space-y-1.5">
              <label for="admin-billing-from" class="block text-xs font-semibold text-[var(--on-surface-variant)]">
                Từ ngày
              </label>
              <input
                id="admin-billing-from"
                data-testid="admin-billing-from"
                pInputText
                type="date"
                class="w-full"
                [ngModel]="dateFrom()"
                (ngModelChange)="onDateChange('from', $event)"
              />
            </div>

            <div class="space-y-1.5">
              <label for="admin-billing-to" class="block text-xs font-semibold text-[var(--on-surface-variant)]">
                Đến ngày
              </label>
              <input
                id="admin-billing-to"
                data-testid="admin-billing-to"
                pInputText
                type="date"
                class="w-full"
                [ngModel]="dateTo()"
                (ngModelChange)="onDateChange('to', $event)"
              />
            </div>

            <div class="space-y-1.5 sm:col-span-2">
              <label for="admin-billing-search" class="block text-xs font-semibold text-[var(--on-surface-variant)]">
                Tìm theo mã đơn, email hoặc mã sao kê
              </label>
              <div class="flex gap-2">
                <input
                  id="admin-billing-search"
                  data-testid="admin-billing-search-input"
                  pInputText
                  type="text"
                  class="w-full"
                  placeholder="Ví dụ: FF-PM-... hoặc learner@..."
                  [ngModel]="searchQuery()"
                  (ngModelChange)="searchQuery.set($event)"
                  (keyup.enter)="loadTransactions()"
                />
                <button
                  type="button"
                  data-testid="admin-billing-search-btn"
                  (click)="loadTransactions()"
                  aria-label="Lọc giao dịch"
                  class="admin-action shrink-0"
                >
                  <lucide-icon name="search" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Lọc</span>
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- Loading / Error / Table -->
        @if (errorMessage(); as errMsg) {
          <div
            role="alert"
            data-testid="admin-billing-error"
            class="p-4 rounded-2xl border border-[var(--error)] bg-[var(--error-soft)] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs sm:text-sm"
          >
            <div class="flex items-start gap-2">
              <lucide-icon name="alert-triangle" [size]="16" class="text-[var(--error)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
              <span>{{ errMsg }}</span>
            </div>
            <button
              type="button"
              (click)="loadTransactions()"
              class="admin-action self-start sm:self-auto"
            >
              Thử lại
            </button>
          </div>
        } @else {
          <div class="admin-table-card">
            <div class="overflow-x-auto">
              <p-table
                [value]="transactions()"
                [loading]="loading()"
                [scrollable]="true"
                styleClass="p-datatable-sm"
                data-testid="admin-billing-table"
              >
                <ng-template #header>
                  <tr>
                    <th>Mã đơn</th>
                    <th>Người học</th>
                    <th>Gói / Cổng</th>
                    <th>Số tiền</th>
                    <th>Trạng thái</th>
                    <th>Thời gian</th>
                    <th>Thao tác</th>
                  </tr>
                </ng-template>
                <ng-template #body let-tx>
                  <tr [attr.data-testid]="'admin-tx-row-' + tx.id">
                    <td>
                      <button
                        type="button"
                        class="text-left text-xs font-semibold font-mono ff-tabular break-all text-[var(--primary)] hover:underline cursor-pointer"
                        [attr.data-testid]="'detail-btn-' + tx.id"
                        (click)="openDetailDrawer(tx)"
                      >
                        {{ tx.transaction_ref }}
                      </button>
                      @if (tx.bank_ref_code) {
                        <div class="text-[11px] text-[var(--on-surface-variant)] font-mono ff-tabular">
                          Sao kê: {{ tx.bank_ref_code }}
                        </div>
                      }
                    </td>
                    <td>
                      <div class="text-xs font-medium text-[var(--on-surface)]">
                        {{ tx.user_full_name || 'Người học' }}
                      </div>
                      <div class="text-[11px] text-[var(--on-surface-variant)] break-all">
                        {{ tx.user_email || tx.user_id }}
                      </div>
                    </td>
                    <td>
                      <div class="text-xs font-medium text-[var(--on-surface)]">{{ tx.plan_code }}</div>
                      <div class="text-[11px] text-[var(--on-surface-variant)]">
                        {{ tx.payment_method }} ({{ tx.provider }})
                      </div>
                    </td>
                    <td class="font-mono ff-tabular text-xs font-semibold text-[var(--on-surface)]">
                      {{ tx.amount_vnd | number }}đ
                    </td>
                    <td>
                      <div class="flex flex-wrap items-center gap-1.5">
                        <p-tag
                          [value]="statusLabel(tx.status)"
                          [severity]="statusSeverity(tx.status)"
                          [icon]="statusPrimeIcon(tx.status)"
                        />
                        @if (tx.late_payment_reconciled) {
                          <p-tag value="Trễ hạn" severity="warn" />
                        }
                        @if (tx.manual_reconciled) {
                          <p-tag value="Thủ công" severity="info" />
                        }
                      </div>
                    </td>
                    <td class="font-mono ff-tabular text-xs text-[var(--on-surface-variant)]">
                      {{ tx.created_at | date: 'HH:mm dd/MM/yyyy' }}
                    </td>
                    <td>
                      <div class="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          [attr.data-testid]="'view-detail-btn-' + tx.id"
                          [attr.aria-label]="'Xem chi tiết giao dịch ' + tx.transaction_ref"
                          (click)="openDetailDrawer(tx)"
                          class="inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-xs font-medium border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] hover:border-[var(--primary)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer whitespace-nowrap"
                        >
                          <lucide-icon name="eye" [size]="13" aria-hidden="true"></lucide-icon>
                          <span>Chi tiết</span>
                        </button>
                        @if (canReconcile(tx)) {
                          <button
                            type="button"
                            [attr.data-testid]="'reconcile-btn-' + tx.id"
                            (click)="openReconcileDialog(tx)"
                            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-[var(--primary)] text-[var(--on-primary)] hover:bg-[var(--primary-container)] transition-colors cursor-pointer whitespace-nowrap"
                          >
                            <lucide-icon name="shield-check" [size]="13" aria-hidden="true"></lucide-icon>
                            <span>Đối soát thủ công</span>
                          </button>
                        }
                      </div>
                    </td>
                  </tr>
                </ng-template>
                <ng-template #emptymessage>
                  <tr>
                    <td colspan="7" class="text-center py-8 text-xs text-[var(--on-surface-variant)]">
                      Không có giao dịch nào khớp với bộ lọc hiện tại.
                    </td>
                  </tr>
                </ng-template>
              </p-table>
            </div>
            @if (total() > pageSize || offset() > 0) {
              <nav aria-label="Phân trang giao dịch" class="admin-table-footer">
                <span class="font-mono ff-tabular">
                  {{ offset() + 1 }}–{{ offset() + transactions().length }} / {{ total() }}
                </span>
                <span class="flex items-center gap-2">
                  <button
                    type="button"
                    class="filter-pill"
                    [disabled]="loading() || offset() === 0"
                    (click)="loadTransactions(offset() - pageSize)"
                  >
                    Trước
                  </button>
                  <button
                    type="button"
                    class="filter-pill"
                    [disabled]="loading() || offset() + pageSize >= total()"
                    (click)="loadTransactions(offset() + pageSize)"
                  >
                    Sau
                  </button>
                </span>
              </nav>
            }
          </div>
        }
      </div>

      <!-- Transaction Detail Drawer -->
      <p-drawer
        ariaCloseLabel="Đóng chi tiết giao dịch"
        position="right"
        header="Chi tiết giao dịch"
        [visible]="detailTx() !== null"
        (visibleChange)="!$event && closeDetailDrawer()"
        [style]="{ width: 'min(30rem, 100vw)' }"
        data-testid="admin-billing-detail-drawer"
      >
        @if (detailTx(); as tx) {
          <div class="space-y-5 text-xs">
            <div class="p-4 rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] flex items-start justify-between gap-3">
              <div class="min-w-0">
                <div class="text-sm font-bold font-mono ff-tabular break-all text-[var(--on-surface)]" data-testid="detail-tx-ref">
                  {{ tx.transaction_ref }}
                </div>
                <div class="text-[var(--on-surface-variant)] mt-1 break-all">
                  {{ tx.user_full_name || 'Người học' }} · {{ tx.user_email || tx.user_id }}
                </div>
              </div>
              <p-tag
                [value]="statusLabel(tx.status)"
                [severity]="statusSeverity(tx.status)"
                [icon]="statusPrimeIcon(tx.status)"
              />
            </div>

            <dl class="space-y-3">
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Số tiền</dt>
                <dd class="font-semibold font-mono ff-tabular text-[var(--primary)]">{{ tx.amount_vnd | number }}đ</dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Gói / Phương thức</dt>
                <dd class="font-medium text-right">{{ tx.plan_code }} · {{ tx.payment_method }} ({{ tx.provider }})</dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Ngày tạo</dt>
                <dd class="font-mono ff-tabular">{{ tx.created_at | date: 'HH:mm dd/MM/yyyy' }}</dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Thanh toán lúc</dt>
                <dd class="font-mono ff-tabular" data-testid="detail-paid-at">
                  {{ tx.paid_at ? (tx.paid_at | date: 'HH:mm dd/MM/yyyy') : '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Mã đơn cổng thanh toán</dt>
                <dd class="font-mono break-all text-right" data-testid="detail-provider-order-id">
                  {{ tx.provider_order_id || '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Mã giao dịch cổng</dt>
                <dd class="font-mono break-all text-right">{{ tx.provider_txn_id || '—' }}</dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Mã sao kê ngân hàng</dt>
                <dd class="font-mono break-all text-right" data-testid="detail-bank-ref-code">
                  {{ tx.bank_ref_code || '—' }}
                </dd>
              </div>
              <div class="flex justify-between gap-3">
                <dt class="text-[var(--on-surface-variant)]">Lý do thất bại</dt>
                <dd class="text-right break-words" data-testid="detail-failure-reason">
                  {{ tx.failure_reason || '—' }}
                </dd>
              </div>
            </dl>

            <div class="pt-4 border-t border-[var(--outline-variant)] space-y-3">
              <h3 class="text-xs font-semibold text-[var(--on-surface)]">Nhật ký đối soát</h3>
              <dl class="space-y-2.5">
                <div class="flex justify-between gap-3">
                  <dt class="text-[var(--on-surface-variant)]">Lý do đối soát</dt>
                  <dd class="text-right break-words" data-testid="detail-reconciliation-reason">
                    {{ tx.reconciliation_reason || '—' }}
                  </dd>
                </div>
                <div class="flex justify-between gap-3">
                  <dt class="text-[var(--on-surface-variant)]">Admin đối soát</dt>
                  <dd class="font-mono break-all text-right" data-testid="detail-reconciled-by">
                    {{ tx.reconciled_by_admin_id || '—' }}
                  </dd>
                </div>
                <div class="flex justify-between gap-3">
                  <dt class="text-[var(--on-surface-variant)]">Thời điểm đối soát</dt>
                  <dd class="font-mono ff-tabular" data-testid="detail-reconciled-at">
                    {{ tx.reconciled_at ? (tx.reconciled_at | date: 'HH:mm dd/MM/yyyy') : '—' }}
                  </dd>
                </div>
              </dl>
            </div>

            @if (canReconcile(tx)) {
              <div class="pt-4 border-t border-[var(--outline-variant)]">
                <button
                  type="button"
                  data-testid="detail-drawer-reconcile-btn"
                  (click)="closeDetailDrawer(); openReconcileDialog(tx)"
                  class="admin-action"
                >
                  <lucide-icon name="shield-check" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Đối soát thủ công</span>
                </button>
              </div>
            }
          </div>
        }
      </p-drawer>

      <!-- Manual Reconciliation Dialog (UC-27) -->
      <p-dialog
        header="Đối soát giao dịch thủ công"
        [modal]="true"
        [visible]="reconcileDialogVisible()"
        (visibleChange)="onDialogVisibleChange($event)"
        [style]="{ width: '32rem', maxWidth: '95vw' }"
        data-testid="admin-reconcile-dialog"
      >
        @if (selectedTx(); as tx) {
          <form [formGroup]="reconcileForm" (ngSubmit)="submitReconcile()" class="space-y-4">
            @if (isTerminalRecovery(tx)) {
              <div
                role="alert"
                data-testid="reconcile-terminal-warning"
                class="p-3.5 rounded-2xl border border-[rgba(180,83,9,0.25)] bg-[var(--warning-soft)] text-xs text-[var(--on-surface)] flex items-start gap-2.5"
              >
                <lucide-icon name="alert-triangle" [size]="15" class="text-[var(--warning)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                <span>
                  <strong>Khôi phục giao dịch trạng thái kết thúc ({{ tx.status }}):</strong>
                  Chỉ xác nhận khi bạn đã đối chiếu sao kê ngân hàng và chắc chắn tiền đã về tài khoản.
                </span>
              </div>
            }

            <div class="p-4 rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-xs space-y-2">
              <div class="flex justify-between gap-2">
                <span class="text-[var(--on-surface-variant)]">Mã đơn hàng</span>
                <strong class="font-mono ff-tabular">{{ tx.transaction_ref }}</strong>
              </div>
              <div class="flex justify-between gap-2">
                <span class="text-[var(--on-surface-variant)]">Người học</span>
                <span class="break-all text-right">{{ tx.user_email || tx.user_id }}</span>
              </div>
              <div class="flex justify-between gap-2">
                <span class="text-[var(--on-surface-variant)]">Số tiền</span>
                <strong class="font-mono ff-tabular text-[var(--primary)]">{{ tx.amount_vnd | number }}đ</strong>
              </div>
              <div class="flex justify-between gap-2">
                <span class="text-[var(--on-surface-variant)]">Trạng thái hiện tại</span>
                <strong>{{ tx.status }}</strong>
              </div>
            </div>

            @if (reconcileError(); as err) {
              <div
                role="alert"
                data-testid="reconcile-error-alert"
                class="p-3.5 rounded-2xl border border-[var(--error)] bg-[var(--error-soft)] text-xs text-[var(--on-surface)]"
              >
                {{ err }}
              </div>
            }

            <div class="space-y-1.5">
              <label for="bank_ref_code" class="block text-xs font-semibold text-[var(--on-surface)]">
                Mã tham chiếu sao kê ngân hàng <span class="text-[var(--error)]">*</span>
              </label>
              <input
                id="bank_ref_code"
                data-testid="reconcile-bank-ref-input"
                pInputText
                type="text"
                formControlName="bank_ref_code"
                class="w-full"
                placeholder="Ví dụ: FT2633100192837"
              />
              @if (reconcileForm.controls.bank_ref_code.invalid && reconcileForm.controls.bank_ref_code.touched) {
                <p class="text-xs text-[var(--error)]">Vui lòng nhập mã sao kê hợp lệ (tối thiểu 3 ký tự).</p>
              }
            </div>

            <div class="space-y-1.5">
              <label for="reconcile_reason" class="block text-xs font-semibold text-[var(--on-surface)]">
                Lý do đối soát (Audit Log) <span class="text-[var(--error)]">*</span>
              </label>
              <textarea
                id="reconcile_reason"
                data-testid="reconcile-reason-input"
                pTextarea
                rows="3"
                formControlName="reason"
                class="w-full"
                placeholder="Mô tả bằng chứng chuyển khoản / đối chiếu sao kê..."
              ></textarea>
              @if (reconcileForm.controls.reason.invalid && reconcileForm.controls.reason.touched) {
                <p class="text-xs text-[var(--error)]">Vui lòng nhập lý do đối soát (tối thiểu 5 ký tự).</p>
              }
            </div>

            <div class="flex flex-wrap justify-end gap-2 pt-2">
              <button
                type="button"
                (click)="closeReconcileDialog()"
                class="admin-action admin-action--secondary !min-h-[36px] !px-4 !text-xs"
              >
                Hủy
              </button>
              <button
                type="button"
                data-testid="reconcile-gateway-btn"
                [disabled]="reconcileForm.controls.reason.invalid || reconciling()"
                (click)="submitGatewayReconcile()"
                class="inline-flex items-center justify-center min-h-[36px] px-4 rounded-full text-xs font-medium border border-[var(--primary)] text-[var(--primary)] bg-[var(--surface-container-lowest)] hover:bg-[var(--primary-soft)] transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Hỏi cổng thanh toán
              </button>
              <button
                type="submit"
                data-testid="reconcile-submit-btn"
                [disabled]="reconcileForm.invalid || reconciling()"
                class="admin-action !min-h-[36px] !px-5 !text-xs"
              >
                {{ reconciling() ? 'Đang đối soát...' : 'Xác nhận đối soát PAID' }}
              </button>
            </div>
          </form>
        }
      </p-dialog>
    </section>
  `,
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
        icon: 'pi pi-shield',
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

  statusPrimeIcon(status: string): string {
    switch ((status || '').toUpperCase()) {
      case 'PAID':
      case 'COMPLETED':
        return 'pi pi-check-circle';
      case 'PENDING':
        return 'pi pi-clock';
      case 'EXPIRED':
      case 'FAILED':
        return 'pi pi-times-circle';
      default:
        return 'pi pi-ban';
    }
  }
}
