import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  OnInit,
  computed,
  effect,
  inject,
  linkedSignal,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Ban,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Crown,
  Download,
  ExternalLink,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  XCircle,
} from 'lucide-angular';
import { ConfirmationService } from 'primeng/api';
import { ConfirmPopupModule } from 'primeng/confirmpopup';
import { AppToastService } from '../../../core/services/app-toast.service';
import { AuthService } from '../../../core/services/auth.service';
import {
  BillingPaymentMethod,
  BillingPlanCode,
  BillingPlanDTO,
  PaymentMethodConfigDTO,
} from '../../../core/services/billing.service';
import { AlertBannerComponent } from '../../../shared/ui/alert-banner/alert-banner.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import { formatVnd } from '../../../shared/utils/currency.util';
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
        ArrowRight,
        Ban,
        Calendar,
        Check,
        CheckCircle2,
        Clock,
        Copy,
        Crown,
        Download,
        ExternalLink,
        Info,
        QrCode,
        RefreshCw,
        ShieldCheck,
        Sparkles,
        XCircle,
      }),
    },
  ],
  imports: [
    RouterLink,
    LucideAngularModule,
    ConfirmPopupModule,
    ErrorStateComponent,
    AlertBannerComponent,
    PageHeaderComponent,
  ],
  templateUrl: './checkout-page.component.html',
  styleUrl: './checkout-page.component.scss',
})
export class CheckoutPageComponent implements OnInit {
  readonly store = inject(BillingCheckoutStore);
  private readonly authService = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly toast = inject(AppToastService);

  readonly formatVnd = formatVnd;
  readonly pendingPanelRef = viewChild<ElementRef<HTMLElement>>('pendingPanelRef');

  readonly editingStep1 = signal<boolean>(false);
  readonly cancelledReturnNotice = signal<boolean>(false);
  readonly copiedField = signal<string | null>(null);
  readonly copyLiveMessage = signal<string>('');
  readonly downloadingQr = signal<boolean>(false);
  readonly qrImageError = linkedSignal<string | null, boolean>({
    source: () => this.store.activeTransaction()?.qr_code_url ?? null,
    computation: () => false,
  });

  private copyResetTimerId: ReturnType<typeof setTimeout> | null = null;
  private lastScrolledTxId: string | null = null;

  readonly methodLabelMap: Record<BillingPaymentMethod, string> = {
    VIETQR: 'VietQR — Chuyển khoản ngân hàng 24/7',
  };

  readonly activeStep = computed<1 | 2>(() =>
    !this.store.activeTransaction() || this.editingStep1() ? 1 : 2,
  );

  readonly isCountdownUrgent = computed<boolean>(() => {
    const remaining = this.store.remainingSeconds();
    return remaining > 0 && remaining < 120;
  });

  readonly currentUser = computed(() =>
    typeof this.authService.currentUser === 'function' ? this.authService.currentUser() : null,
  );

  readonly isPremiumUser = computed<boolean>(() => {
    const tier = (this.currentUser()?.tier || '').toUpperCase();
    return tier === 'PRO' || tier === 'PREMIUM';
  });

  readonly currentPremiumExpiryLabel = computed<string | null>(() => {
    const iso = this.currentUser()?.premiumExpiresAt;
    return iso ? this.formatDateVi(iso) : null;
  });

  readonly projectedExpiryLabel = computed<string | null>(() => {
    if (!this.isPremiumUser()) {
      return null;
    }
    const plan = this.store.selectedPlanInfo();
    const durationDays =
      plan?.duration_days ?? (this.store.selectedPlan() === 'PREMIUM_YEARLY' ? 365 : 30);
    const existingIso = this.currentUser()?.premiumExpiresAt;
    const existingMs = existingIso ? Date.parse(existingIso) : Number.NaN;
    const baseMs = !Number.isNaN(existingMs) && existingMs > Date.now() ? existingMs : Date.now();
    const extendedIso = new Date(baseMs + durationDays * 86_400_000).toISOString();
    return this.formatDateVi(extendedIso);
  });

  readonly allMethodsDisabled = computed<boolean>(() => {
    const methods = this.store.availableMethods();
    return methods.length > 0 && methods.every((m) => !m.enabled);
  });

  readonly stepStatus = computed<{
    step1: 'done' | 'active';
    step2: 'done' | 'active' | 'pending';
  }>(() => {
    if (this.store.isPaid()) {
      return { step1: 'done', step2: 'done' };
    }
    if (this.activeStep() === 2) {
      return { step1: 'done', step2: 'active' };
    }
    return { step1: 'active', step2: 'pending' };
  });

  readonly activeStatusLabel = computed<string>(() => {
    const status = this.store.activeTransaction()?.status;
    switch (status) {
      case 'PAID':
      case 'COMPLETED':
        return 'Thanh toán thành công';
      case 'EXPIRED':
        return 'Giao dịch đã hết hạn';
      case 'CANCELLED':
        return 'Giao dịch đã được hủy';
      case 'FAILED':
        return 'Thanh toán không thành công';
      default:
        return 'Đang chờ thanh toán';
    }
  });

  readonly activeStatusDescription = computed<string>(() => {
    const status = this.store.activeTransaction()?.status;
    switch (status) {
      case 'EXPIRED':
        return 'Mã VietQR có hiệu lực trong 15 phút đã hết hạn. Nếu bạn chưa hoàn tất chuyển khoản, tài khoản của bạn chưa bị trừ phí.';
      case 'CANCELLED':
        return 'Đơn thanh toán này đã được hủy theo yêu cầu. Bạn có thể tạo giao dịch mới hoặc chọn lại gói phù hợp bất cứ lúc nào.';
      case 'FAILED':
        return 'Giao dịch chưa thể hoàn tất từ phía ngân hàng hoặc cổng thanh toán. Vui lòng thử tạo giao dịch mới.';
      default:
        return 'Vui lòng quét mã VietQR hoặc chuyển khoản đúng thông tin để kích hoạt tự động.';
    }
  });

  constructor() {
    effect(() => {
      const tx = this.store.activeTransaction();
      const panelEl = this.pendingPanelRef()?.nativeElement;
      if (!tx || tx.status !== 'PENDING' || !panelEl) {
        return;
      }
      if (tx.transaction_id === this.lastScrolledTxId) {
        return;
      }
      this.lastScrolledTxId = tx.transaction_id;
      if (
        typeof window !== 'undefined' &&
        window.innerWidth < 1024 &&
        typeof panelEl.scrollIntoView === 'function'
      ) {
        panelEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });

    this.destroyRef.onDestroy(() => {
      if (this.copyResetTimerId !== null) {
        clearTimeout(this.copyResetTimerId);
        this.copyResetTimerId = null;
      }
    });
  }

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
      this.editingStep1.set(false);
      this.store.resumeTransaction(txId);
    }
  }

  methodDisplayName(method?: PaymentMethodConfigDTO | null): string {
    const raw = method?.display_name?.trim();
    if (!raw) {
      return this.methodLabelMap[method?.method ?? 'VIETQR'];
    }
    const cleaned = raw
      .replace(/\s*\(?\bpayos\b\)?\s*/gi, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    return cleaned || this.methodLabelMap[method?.method ?? 'VIETQR'];
  }

  planDisplayName(planCode: string): string {
    if (planCode === 'PREMIUM_YEARLY') {
      return 'Premium Hàng Năm';
    }
    return 'Premium Hàng Tháng';
  }

  annualMonthlyEquivalent(plan: BillingPlanDTO): string {
    return formatVnd(Math.round(plan.amount_vnd / 12));
  }

  annualSavingsAmount(plan: BillingPlanDTO): number {
    const monthlyAmount =
      this.store.plans().find((p) => p.plan_code === 'PREMIUM_MONTHLY')?.amount_vnd ?? 99000;
    return Math.max(0, monthlyAmount * 12 - plan.amount_vnd);
  }

  goToStep1(): void {
    if (this.store.isPaid()) {
      return;
    }
    this.editingStep1.set(true);
  }

  goToStep2(): void {
    if (!this.store.activeTransaction()) {
      return;
    }
    this.editingStep1.set(false);
  }

  onPlanKeydown(event: KeyboardEvent, currentIndex: number): void {
    const plans = this.store.plans();
    if (plans.length < 2) {
      return;
    }
    let nextIndex: number | null = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      nextIndex = (currentIndex + 1) % plans.length;
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      nextIndex = (currentIndex - 1 + plans.length) % plans.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = plans.length - 1;
    }
    if (nextIndex === null) {
      return;
    }
    event.preventDefault();
    const targetPlan = plans[nextIndex];
    this.store.selectPlan(targetPlan.plan_code);
    document
      .querySelector<HTMLButtonElement>(`[data-testid="plan-card-${targetPlan.plan_code}"]`)
      ?.focus();
  }

  onCreateCheckout(): void {
    this.cancelledReturnNotice.set(false);
    this.qrImageError.set(false);
    this.lastScrolledTxId = null;
    this.editingStep1.set(false);
    this.store.createOrRefreshCheckout();
  }

  onQrImageError(): void {
    this.qrImageError.set(true);
  }

  async downloadQrImage(qrUrl: string, transactionRef: string): Promise<void> {
    if (!qrUrl || this.downloadingQr()) {
      return;
    }
    this.downloadingQr.set(true);
    try {
      const response = await fetch(qrUrl);
      if (!response.ok) {
        throw new Error('QR fetch failed');
      }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = `focusflow-vietqr-${transactionRef}.png`;
      link.click();
      URL.revokeObjectURL(objectUrl);
      this.toast.success('Đã tải ảnh mã QR', 'Bạn có thể mở ảnh trong ứng dụng ngân hàng để quét.', {
        life: 3000,
      });
    } catch {
      window.open(qrUrl, '_blank', 'noopener,noreferrer');
      this.toast.info(
        'Đã mở ảnh mã QR',
        'Nhấn giữ hoặc lưu ảnh mã QR để tải lên ứng dụng ngân hàng.',
        { life: 3500 },
      );
    } finally {
      this.downloadingQr.set(false);
    }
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

  async copyText(
    fieldKey: string,
    label: string,
    value: string | number | null | undefined,
  ): Promise<void> {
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
      this.copyLiveMessage.set(
        `Không thể sao chép tự động ${label}. Vui lòng chọn và sao chép thủ công.`,
      );
      this.toast.warn('Sao chép thủ công', `Vui lòng chọn và sao chép thủ công ${label}.`, {
        life: 3000,
      });
    }
  }

  private formatDateVi(isoDate: string): string | null {
    const parsed = new Date(isoDate);
    if (Number.isNaN(parsed.getTime())) {
      return null;
    }
    try {
      return new Intl.DateTimeFormat('vi-VN', {
        timeZone: 'Asia/Ho_Chi_Minh',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      }).format(parsed);
    } catch {
      return new Intl.DateTimeFormat('vi-VN', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      }).format(parsed);
    }
  }
}
