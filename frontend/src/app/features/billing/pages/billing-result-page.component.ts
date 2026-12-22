import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subscription, take } from 'rxjs';
import {
  AlertTriangle,
  ArrowRight,
  Ban,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from 'lucide-angular';
import { normalizeApiError } from '../../../core/api/error-messages';
import { AppToastService } from '../../../core/services/app-toast.service';
import { AuthService } from '../../../core/services/auth.service';
import {
  BillingPaymentMethod,
  BillingService,
  PaymentTransactionDTO,
} from '../../../core/services/billing.service';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { formatVnd } from '../../../shared/utils/currency.util';

const RESULT_POLL_INTERVAL_MS = 2500;
const RESULT_POLL_TIMEOUT_MS = 30000;
const RESULT_POLL_TIMEOUT_SECONDS = Math.round(RESULT_POLL_TIMEOUT_MS / 1000);
const COUNTDOWN_TICK_MS = 1000;

export type BillingResultState =
  | 'loading'
  | 'polling'
  | 'paid'
  | 'failed'
  | 'cancelled'
  | 'expired'
  | 'timeout'
  | 'missing_ref'
  | 'error';

@Component({
  selector: 'app-billing-result-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowRight,
        Ban,
        Check,
        CheckCircle2,
        Clock,
        Copy,
        Info,
        RefreshCw,
        ShieldCheck,
        XCircle,
      }),
    },
  ],
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  templateUrl: './billing-result-page.component.html',
})
export class BillingResultPageComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly billingService = inject(BillingService);
  private readonly authService = inject(AuthService);
  private readonly toast = inject(AppToastService);
  private readonly destroyRef = inject(DestroyRef);

  readonly formatVnd = formatVnd;
  readonly pollTimeoutSeconds = RESULT_POLL_TIMEOUT_SECONDS;

  readonly state = signal<BillingResultState>('loading');
  readonly transaction = signal<PaymentTransactionDTO | null>(null);
  readonly transactionRef = signal<string | null>(null);
  readonly pollingRemainingSeconds = signal<number>(RESULT_POLL_TIMEOUT_SECONDS);
  readonly checkingNow = signal<boolean>(false);
  readonly copiedRef = signal<boolean>(false);
  readonly errorMessage = signal<string | null>(null);
  readonly errorCode = signal<string | null>(null);
  readonly errorCorrelationId = signal<string | null>(null);
  readonly errorIsOffline = signal<boolean>(false);
  readonly errorIsTimeout = signal<boolean>(false);

  private pollTimerId: ReturnType<typeof setInterval> | null = null;
  private countdownTimerId: ReturnType<typeof setInterval> | null = null;
  private copyResetTimerId: ReturnType<typeof setTimeout> | null = null;
  private activeVerifySub: Subscription | null = null;
  private pollDeadlineMs = 0;
  private pollInFlight = false;
  private readonly subs = new Set<Subscription>();

  readonly pollingProgressPercent = computed<number>(() => {
    const remaining = this.pollingRemainingSeconds();
    const elapsed = RESULT_POLL_TIMEOUT_SECONDS - remaining;
    return Math.min(100, Math.max(0, Math.round((elapsed / RESULT_POLL_TIMEOUT_SECONDS) * 100)));
  });

  readonly methodDisplay = computed<string>(() => {
    const method: BillingPaymentMethod | undefined = this.transaction()?.payment_method;
    if (method === 'VIETQR') {
      return 'VietQR — Chuyển khoản ngân hàng';
    }
    return 'VietQR';
  });

  readonly planDisplay = computed<string>(() => {
    const planCode = this.transaction()?.plan_code;
    if (planCode === 'PREMIUM_YEARLY') {
      return 'Premium Hàng Năm (365 ngày)';
    }
    return 'Premium Hàng Tháng (30 ngày)';
  });

  readonly formattedPaidAt = computed<string | null>(() => {
    const iso = this.transaction()?.paid_at;
    return iso ? this.formatDateTimeVi(iso) : null;
  });

  readonly updatedPremiumExpiryLabel = computed<string | null>(() => {
    const currentUser =
      typeof this.authService.currentUser === 'function' ? this.authService.currentUser() : null;
    const iso = currentUser?.premiumExpiresAt;
    return iso ? this.formatDateVi(iso) : null;
  });

  readonly retryCheckoutQueryParams = computed<Record<string, string> | null>(() => {
    const planCode = this.transaction()?.plan_code;
    return planCode ? { plan: planCode } : null;
  });

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.stopPolling();
      if (this.copyResetTimerId !== null) {
        clearTimeout(this.copyResetTimerId);
        this.copyResetTimerId = null;
      }
      for (const sub of this.subs) {
        sub.unsubscribe();
      }
      this.subs.clear();
    });
  }

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    // Security invariant (Decision 3): ONLY extract reference identifier from URL.
    // NEVER trust URL status flags (code, status, cancel) — always verify directly with backend.
    const rawRef = params.get('ref')?.trim() || params.get('orderCode')?.trim() || '';
    const ref = rawRef.split('?')[0].split('&')[0].trim();

    if (!ref) {
      this.state.set('missing_ref');
      return;
    }

    this.transactionRef.set(ref);
    this.verifyFromServer(ref, true);
  }

  retryVerify(): void {
    const ref = this.transactionRef();
    if (!ref) {
      return;
    }
    this.stopPolling();
    this.verifyFromServer(ref, true);
  }

  checkNow(): void {
    const ref = this.transactionRef();
    if (!ref || this.pollInFlight) {
      return;
    }
    this.checkingNow.set(true);
    this.verifyFromServer(ref, false);
  }

  async copyTransactionRef(): Promise<void> {
    const ref = this.transaction()?.transaction_ref || this.transactionRef();
    if (!ref) {
      return;
    }
    try {
      await navigator.clipboard.writeText(ref);
      this.copiedRef.set(true);
      this.toast.success('Đã sao chép', `Đã sao chép mã đơn hàng ${ref}.`, { life: 2500 });
      if (this.copyResetTimerId !== null) {
        clearTimeout(this.copyResetTimerId);
      }
      this.copyResetTimerId = setTimeout(() => {
        this.copyResetTimerId = null;
        this.copiedRef.set(false);
      }, 2000);
    } catch {
      this.toast.warn('Sao chép thủ công', 'Vui lòng chọn và sao chép thủ công mã đơn hàng.', {
        life: 3000,
      });
    }
  }

  private verifyFromServer(ref: string, startPollingIfPending: boolean): void {
    if (startPollingIfPending) {
      this.state.set('loading');
      this.errorMessage.set(null);
      this.errorCode.set(null);
      this.errorCorrelationId.set(null);
      this.errorIsOffline.set(false);
      this.errorIsTimeout.set(false);
    }

    this.activeVerifySub?.unsubscribe();
    this.pollInFlight = true;
    const sub = this.billingService.getTransactionByRef(ref).subscribe({
      next: (tx) => {
        this.pollInFlight = false;
        this.checkingNow.set(false);
        this.activeVerifySub = null;
        this.transaction.set(tx);
        this.applyServerStatus(tx, startPollingIfPending);
      },
      error: (err: unknown) => {
        this.pollInFlight = false;
        this.checkingNow.set(false);
        this.activeVerifySub = null;
        this.stopPolling();
        const normalized = normalizeApiError(
          err,
          'Không thể xác minh trạng thái giao dịch lúc này. Vui lòng thử lại.',
        );
        this.state.set('error');
        this.errorMessage.set(normalized.message);
        this.errorCode.set(normalized.code);
        this.errorCorrelationId.set(normalized.correlationId);
        this.errorIsOffline.set(normalized.isOffline);
        this.errorIsTimeout.set(normalized.isTimeout);
      },
    });
    this.activeVerifySub = sub;
    this.trackSub(sub);
  }

  private applyServerStatus(tx: PaymentTransactionDTO, allowStartPoll: boolean): void {
    const status = (tx.status || '').toUpperCase();
    if (status === 'PAID' || status === 'COMPLETED') {
      this.stopPolling();
      this.state.set('paid');
      this.refreshAuthSession();
      return;
    }

    if (status === 'FAILED') {
      this.stopPolling();
      this.state.set('failed');
      return;
    }

    if (status === 'CANCELLED') {
      this.stopPolling();
      this.state.set('cancelled');
      return;
    }

    if (status === 'EXPIRED') {
      this.stopPolling();
      this.state.set('expired');
      return;
    }

    // Still PENDING — wait politely for IPN settlement up to 30 seconds
    this.state.set('polling');
    if (allowStartPoll) {
      this.pollDeadlineMs = Date.now() + RESULT_POLL_TIMEOUT_MS;
      this.pollingRemainingSeconds.set(RESULT_POLL_TIMEOUT_SECONDS);
      this.startPolling(tx.transaction_ref);
    }
  }

  private startPolling(ref: string): void {
    this.stopPolling();
    this.countdownTimerId = setInterval(() => {
      const remaining = Math.max(0, Math.ceil((this.pollDeadlineMs - Date.now()) / 1000));
      this.pollingRemainingSeconds.set(remaining);
    }, COUNTDOWN_TICK_MS);

    this.pollTimerId = setInterval(() => {
      if (Date.now() >= this.pollDeadlineMs) {
        this.stopPolling();
        this.pollingRemainingSeconds.set(0);
        this.state.set('timeout');
        return;
      }
      if (this.pollInFlight) {
        return;
      }
      this.verifyFromServer(ref, false);
    }, RESULT_POLL_INTERVAL_MS);
  }

  private stopPolling(): void {
    if (this.pollTimerId !== null) {
      clearInterval(this.pollTimerId);
      this.pollTimerId = null;
    }
    if (this.countdownTimerId !== null) {
      clearInterval(this.countdownTimerId);
      this.countdownTimerId = null;
    }
    if (this.activeVerifySub !== null) {
      this.activeVerifySub.unsubscribe();
      this.activeVerifySub = null;
    }
    this.pollInFlight = false;
  }

  private refreshAuthSession(): void {
    const request$ =
      typeof this.authService.refreshSession === 'function'
        ? this.authService.refreshSession()
        : this.authService.checkSession();
    request$.pipe(take(1)).subscribe({
      error: () => undefined,
    });
  }

  private trackSub(sub: Subscription): void {
    this.subs.add(sub);
    sub.add(() => this.subs.delete(sub));
  }

  private formatDateTimeVi(isoDate: string): string {
    const parsed = new Date(isoDate);
    if (Number.isNaN(parsed.getTime())) {
      return isoDate;
    }
    try {
      return new Intl.DateTimeFormat('vi-VN', {
        timeZone: 'Asia/Ho_Chi_Minh',
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      }).format(parsed);
    } catch {
      return new Intl.DateTimeFormat('vi-VN', {
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      }).format(parsed);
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
