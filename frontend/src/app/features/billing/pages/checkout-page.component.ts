import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  CreditCard,
  ExternalLink,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Wallet,
  XCircle,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { ConfirmPopupModule } from 'primeng/confirmpopup';
import { TagModule } from 'primeng/tag';
import { AppToastService } from '../../../core/services/app-toast.service';
import {
  BillingPaymentMethod,
  BillingPlanCode,
} from '../../../core/services/billing.service';
import { AlertBannerComponent } from '../../../shared/ui/alert-banner/alert-banner.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { BillingCheckoutStore } from '../data/billing-checkout.store';

@Component({
  selector: 'app-checkout-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    BillingCheckoutStore,
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowLeft,
        Check,
        CheckCircle2,
        Clock,
        Copy,
        CreditCard,
        ExternalLink,
        Info,
        QrCode,
        RefreshCw,
        ShieldCheck,
        Smartphone,
        Sparkles,
        Wallet,
        XCircle,
      }),
    },
  ],
  imports: [
    DecimalPipe,
    RouterLink,
    LucideAngularModule,
    ConfirmPopupModule,
    TagModule,
    ErrorStateComponent,
    AlertBannerComponent,
  ],
  templateUrl: './checkout-page.component.html',
})
export class CheckoutPageComponent implements OnInit {
  readonly store = inject(BillingCheckoutStore);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly toast = inject(AppToastService);

  readonly cancelledReturnNotice = signal<boolean>(false);
  readonly copiedField = signal<string | null>(null);
  readonly copyLiveMessage = signal<string>('');
  private copyResetTimerId: ReturnType<typeof setTimeout> | null = null;

  constructor() {
    this.destroyRef.onDestroy(() => {
      if (this.copyResetTimerId !== null) {
        clearTimeout(this.copyResetTimerId);
        this.copyResetTimerId = null;
      }
    });
  }

  readonly methodLabelMap: Record<BillingPaymentMethod, string> = {
    VIETQR: 'VietQR — Chuyển khoản ngân hàng 24/7',
    MOMO: 'Ví MoMo',
    VNPAY: 'VNPay — ATM / QR / Thẻ quốc tế',
  };

  readonly activeStatusLabel = computed<string>(() => {
    const status = this.store.activeTransaction()?.status;
    switch (status) {
      case 'PAID':
      case 'COMPLETED':
        return 'Đã thanh toán thành công';
      case 'EXPIRED':
        return 'Đơn thanh toán đã hết hạn (15 phút)';
      case 'CANCELLED':
        return 'Đơn thanh toán đã bị hủy';
      case 'FAILED':
        return 'Giao dịch không thành công';
      default:
        return 'Đang chờ thanh toán';
    }
  });

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    const planParam = params.get('plan');
    const txId = params.get('tx');
    const cancelled = params.get('cancelled');

    if (cancelled === '1' || cancelled === 'true') {
      this.cancelledReturnNotice.set(true);
    }

    const preferredPlan: BillingPlanCode | undefined =
      planParam === 'PREMIUM_MONTHLY' || planParam === 'PREMIUM_YEARLY' ? planParam : undefined;

    this.store.loadConfig(preferredPlan);
    if (txId) {
      this.store.resumeTransaction(txId);
    }
  }

  methodIcon(method: BillingPaymentMethod): string {
    switch (method) {
      case 'VIETQR':
        return 'qr-code';
      case 'MOMO':
        return 'wallet';
      case 'VNPAY':
        return 'credit-card';
    }
  }

  planDisplayName(planCode: string): string {
    if (planCode === 'PREMIUM_YEARLY') {
      return 'Premium Hàng Năm (365 ngày)';
    }
    return 'Premium Hàng Tháng (30 ngày)';
  }

  onCreateCheckout(): void {
    this.cancelledReturnNotice.set(false);
    this.store.createOrRefreshCheckout();
  }

  onConfirmCancel(event: Event): void {
    if (this.confirmationService) {
      this.confirmationService.confirm({
        key: 'checkout-cancel',
        target: event.currentTarget as EventTarget,
        message: 'Bạn có chắc chắn muốn hủy đơn thanh toán đang chờ này không?',
        header: 'Hủy đơn thanh toán',
        acceptLabel: 'Hủy đơn hàng',
        rejectLabel: 'Giữ lại',
        acceptButtonStyleClass: 'p-button-danger p-button-sm',
        rejectButtonStyleClass: 'p-button-text p-button-sm',
        accept: () => {
          this.store.cancelActiveTransaction();
        },
      });
      return;
    }
    this.store.cancelActiveTransaction();
  }

  async copyText(fieldKey: string, label: string, value: string | number | null | undefined): Promise<void> {
    if (value === null || value === undefined || String(value).trim() === '') {
      return;
    }
    const text = String(value);
    try {
      await navigator.clipboard.writeText(text);
      this.copiedField.set(fieldKey);
      this.copyLiveMessage.set(`Đã sao chép ${label}: ${text}`);
      this.toast.success('Đã sao chép', `Đã sao chép ${label} vào bộ nhớ tạm.`, {
        life: 2500,
      });
      if (this.copyResetTimerId !== null) {
        clearTimeout(this.copyResetTimerId);
      }
      this.copyResetTimerId = setTimeout(() => {
        this.copyResetTimerId = null;
        if (this.copiedField() === fieldKey) {
          this.copiedField.set(null);
        }
      }, 2000);
    } catch {
      this.copyLiveMessage.set(`Không thể sao chép tự động ${label}. Vui lòng chọn và sao chép thủ công.`);
      this.toast.warn('Sao chép thủ công', `Vui lòng chọn và sao chép thủ công ${label}.`, {
        life: 3000,
      });
    }
  }
}
