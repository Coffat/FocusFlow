import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  XCircle,
} from 'lucide-angular';
import { TagModule } from 'primeng/tag';
import { normalizeApiError } from '../../../core/api/error-messages';
import { AuthService } from '../../../core/services/auth.service';
import {
  BillingPaymentMethod,
  BillingService,
  PaymentTransactionDTO,
} from '../../../core/services/billing.service';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';

const RESULT_POLL_INTERVAL_MS = 2500;
const RESULT_POLL_TIMEOUT_MS = 30000;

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
        CheckCircle2,
        Clock,
        RefreshCw,
        XCircle,
      }),
    },
  ],
  imports: [DatePipe, DecimalPipe, RouterLink, LucideAngularModule, TagModule, ErrorStateComponent],
  templateUrl: './billing-result-page.component.html',
})
export class BillingResultPageComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly billingService = inject(BillingService);
  private readonly authService = inject(AuthService);
  private readonly destroyRef = inject(DestroyRef);

  readonly state = signal<BillingResultState>('loading');
  readonly transaction = signal<PaymentTransactionDTO | null>(null);
  readonly transactionRef = signal<string | null>(null);
  readonly errorMessage = signal<string | null>(null);
  readonly errorCode = signal<string | null>(null);
  readonly errorCorrelationId = signal<string | null>(null);
  readonly errorIsOffline = signal<boolean>(false);
  readonly errorIsTimeout = signal<boolean>(false);

  private pollTimerId: ReturnType<typeof setInterval> | null = null;
  private activeVerifySub: Subscription | null = null;
  private pollDeadlineMs = 0;
  private pollInFlight = false;
  private readonly subs = new Set<Subscription>();

  readonly methodDisplay = computed<string>(() => {
    const method: BillingPaymentMethod | undefined = this.transaction()?.payment_method;
    switch (method) {
      case 'VIETQR':
        return 'VietQR (Chuyển khoản ngân hàng)';
      case 'MOMO':
        return 'Ví MoMo';
      case 'VNPAY':
        return 'VNPay';
      default:
        return 'Cổng thanh toán trực tuyến';
    }
  });

  readonly planDisplay = computed<string>(() => {
    const planCode = this.transaction()?.plan_code;
    if (planCode === 'PREMIUM_YEARLY') {
      return 'Premium Hàng Năm (365 ngày)';
    }
    return 'Premium Hàng Tháng (30 ngày)';
  });

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.stopPolling();
      for (const sub of this.subs) {
        sub.unsubscribe();
      }
      this.subs.clear();
    });
  }

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    // Security invariant (Decision 3): ONLY extract reference identifier from URL.
    // NEVER trust URL status flags (vnp_ResponseCode, resultCode, status, code, cancel).
    const ref =
      params.get('ref')?.trim() ||
      params.get('vnp_TxnRef')?.trim() ||
      params.get('orderId')?.trim() ||
      '';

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
        this.activeVerifySub = null;
        this.transaction.set(tx);
        this.applyServerStatus(tx, startPollingIfPending);
      },
      error: (err: unknown) => {
        this.pollInFlight = false;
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
      this.startPolling(tx.transaction_ref);
    }
  }

  private startPolling(ref: string): void {
    this.stopPolling();
    this.pollTimerId = setInterval(() => {
      if (Date.now() >= this.pollDeadlineMs) {
        this.stopPolling();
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
    if (this.activeVerifySub !== null) {
      this.activeVerifySub.unsubscribe();
      this.activeVerifySub = null;
    }
    this.pollInFlight = false;
  }

  private refreshAuthSession(): void {
    if (typeof this.authService.refreshSession === 'function') {
      const sub = this.authService.refreshSession().subscribe();
      this.trackSub(sub);
      return;
    }
    const sub = this.authService.checkSession().subscribe();
    this.trackSub(sub);
  }

  private trackSub(sub: Subscription): void {
    this.subs.add(sub);
    sub.add(() => this.subs.delete(sub));
  }
}
