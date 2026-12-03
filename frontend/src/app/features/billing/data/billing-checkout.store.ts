import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { Subscription } from 'rxjs';
import { type NormalizedApiError, normalizeApiError } from '../../../core/api/error-messages';
import { AuthService } from '../../../core/services/auth.service';
import {
  BillingConfigResponseDTO,
  BillingPaymentMethod,
  BillingPlanCode,
  BillingPlanDTO,
  BillingService,
  CheckoutResponseDTO,
  PaymentMethodConfigDTO,
  PaymentTransactionDTO,
} from '../../../core/services/billing.service';

const POLL_INTERVAL_MS = 4000;
const COUNTDOWN_TICK_MS = 1000;

@Injectable()
export class BillingCheckoutStore {
  private readonly billingService = inject(BillingService);
  private readonly authService = inject(AuthService);
  private readonly destroyRef = inject(DestroyRef);

  private readonly _config = signal<BillingConfigResponseDTO | null>(null);
  private readonly _selectedPlan = signal<BillingPlanCode>('PREMIUM_MONTHLY');
  private readonly _selectedMethod = signal<BillingPaymentMethod>('VIETQR');
  private readonly _activeTransaction = signal<CheckoutResponseDTO | null>(null);
  private readonly _loadingConfig = signal<boolean>(false);
  private readonly _submitting = signal<boolean>(false);
  private readonly _cancelling = signal<boolean>(false);
  private readonly _mockConfirming = signal<boolean>(false);
  private readonly _errorState = signal<NormalizedApiError | null>(null);
  private readonly _remainingSeconds = signal<number>(0);

  readonly config = this._config.asReadonly();
  readonly selectedPlan = this._selectedPlan.asReadonly();
  readonly selectedMethod = this._selectedMethod.asReadonly();
  readonly activeTransaction = this._activeTransaction.asReadonly();
  readonly loadingConfig = this._loadingConfig.asReadonly();
  readonly submitting = this._submitting.asReadonly();
  readonly cancelling = this._cancelling.asReadonly();
  readonly mockConfirming = this._mockConfirming.asReadonly();
  readonly errorState = this._errorState.asReadonly();
  readonly error = computed<string | null>(() => this._errorState()?.message ?? null);
  readonly errorCode = computed<string | null>(() => this._errorState()?.code ?? null);
  readonly errorCorrelationId = computed<string | null>(
    () => this._errorState()?.correlationId ?? null,
  );
  readonly remainingSeconds = this._remainingSeconds.asReadonly();

  readonly plans = computed<BillingPlanDTO[]>(() => this._config()?.plans ?? []);
  readonly availableMethods = computed<PaymentMethodConfigDTO[]>(
    () => this._config()?.available_methods ?? [],
  );
  readonly checkoutEnabled = computed<boolean>(() => Boolean(this._config()?.checkout_enabled));
  readonly mockConfirmEnabled = computed<boolean>(() =>
    Boolean(this._config()?.mock_confirm_enabled),
  );
  readonly selectedPlanInfo = computed<BillingPlanDTO | null>(
    () => this.plans().find((plan) => plan.plan_code === this._selectedPlan()) ?? null,
  );
  readonly selectedMethodInfo = computed<PaymentMethodConfigDTO | null>(
    () => this.availableMethods().find((m) => m.method === this._selectedMethod()) ?? null,
  );
  readonly hasSelectionChangedFromActive = computed<boolean>(() => {
    const tx = this._activeTransaction();
    if (!tx || tx.status !== 'PENDING') {
      return false;
    }
    return (
      tx.plan_code !== this._selectedPlan() || tx.payment_method !== this._selectedMethod()
    );
  });
  readonly isPaid = computed<boolean>(() => {
    const status = this._activeTransaction()?.status;
    return status === 'PAID' || status === 'COMPLETED';
  });
  readonly isPending = computed<boolean>(() => {
    const tx = this._activeTransaction();
    return Boolean(tx && tx.status === 'PENDING' && this._remainingSeconds() > 0);
  });
  readonly isTerminalFailure = computed<boolean>(() => {
    const status = this._activeTransaction()?.status;
    return status === 'EXPIRED' || status === 'FAILED' || status === 'CANCELLED';
  });
  readonly formattedCountdown = computed<string>(() => {
    const total = this._remainingSeconds();
    const mins = Math.floor(total / 60)
      .toString()
      .padStart(2, '0');
    const secs = (total % 60).toString().padStart(2, '0');
    return `${mins}:${secs}`;
  });

  private countdownTimerId: ReturnType<typeof setInterval> | null = null;
  private pollTimerId: ReturnType<typeof setInterval> | null = null;
  private pollSub: Subscription | null = null;
  private activeSubs = new Set<Subscription>();
  private pollInFlight = false;
  private lastAction: (() => void) | null = null;

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.stopTracking();
      this.lastAction = null;
      for (const sub of this.activeSubs) {
        sub.unsubscribe();
      }
      this.activeSubs.clear();
    });
  }

  loadConfig(preferredPlan?: BillingPlanCode, preferredMethod?: BillingPaymentMethod): void {
    this.lastAction = () => this.loadConfig(preferredPlan, preferredMethod);
    if (preferredPlan) {
      this._selectedPlan.set(preferredPlan);
    }
    this._loadingConfig.set(true);
    this._errorState.set(null);

    const sub = this.billingService.getBillingConfig().subscribe({
      next: (config) => {
        this._config.set(config);
        this._loadingConfig.set(false);

        const methods = config.available_methods ?? [];
        if (!this._activeTransaction()) {
          if (preferredMethod && methods.some((m) => m.method === preferredMethod && m.enabled)) {
            this._selectedMethod.set(preferredMethod);
          } else {
            const firstEnabled = methods.find((m) => m.enabled);
            if (firstEnabled) {
              this._selectedMethod.set(firstEnabled.method);
            }
          }
        }
      },
      error: (err: unknown) => {
        this._loadingConfig.set(false);
        this._errorState.set(
          normalizeApiError(err, 'Không thể tải cấu hình cổng thanh toán.'),
        );
      },
    });
    this.trackSub(sub);
  }

  selectPlan(plan: BillingPlanCode): void {
    this._selectedPlan.set(plan);
    this._errorState.set(null);
  }

  selectMethod(method: BillingPaymentMethod): void {
    const info = this.availableMethods().find((m) => m.method === method);
    if (info && !info.enabled) {
      return;
    }
    this._selectedMethod.set(method);
    this._errorState.set(null);
  }

  createOrRefreshCheckout(): void {
    if (!this.checkoutEnabled() || this._submitting()) {
      return;
    }

    this.lastAction = () => this.createOrRefreshCheckout();
    this._submitting.set(true);
    this._errorState.set(null);
    this.stopTracking();

    const sub = this.billingService
      .createCheckout(this._selectedPlan(), this._selectedMethod())
      .subscribe({
        next: (tx) => {
          this._submitting.set(false);
          this._activeTransaction.set(tx);
          this.handleTransactionTracking(tx);
        },
        error: (err: unknown) => {
          this._submitting.set(false);
          this._errorState.set(
            normalizeApiError(
              err,
              'Không thể khởi tạo đơn thanh toán lúc này. Vui lòng thử lại.',
            ),
          );
        },
      });
    this.trackSub(sub);
  }

  resumeTransaction(transactionId: string): void {
    if (!transactionId.trim()) {
      return;
    }

    this.lastAction = () => this.resumeTransaction(transactionId);
    this._submitting.set(true);
    this._errorState.set(null);
    this.stopTracking();

    const sub = this.billingService.getTransaction(transactionId).subscribe({
      next: (txDto) => {
        this._submitting.set(false);
        const mapped = this.mapTransactionToCheckout(txDto);
        this._activeTransaction.set(mapped);
        if (txDto.plan_code === 'PREMIUM_MONTHLY' || txDto.plan_code === 'PREMIUM_YEARLY') {
          this._selectedPlan.set(txDto.plan_code);
        }
        this._selectedMethod.set(txDto.payment_method);
        this.handleTransactionTracking(mapped);
      },
      error: (err: unknown) => {
        this._submitting.set(false);
        this._errorState.set(
          normalizeApiError(err, 'Không tìm thấy đơn thanh toán yêu cầu hoặc đã hết hạn.'),
        );
      },
    });
    this.trackSub(sub);
  }

  cancelActiveTransaction(): void {
    const current = this._activeTransaction();
    if (!current || current.status !== 'PENDING' || this._cancelling()) {
      return;
    }

    this.lastAction = () => this.cancelActiveTransaction();
    this._cancelling.set(true);
    this._errorState.set(null);

    const sub = this.billingService.cancelTransaction(current.transaction_id).subscribe({
      next: (cancelled) => {
        this._cancelling.set(false);
        this.stopTracking();
        this._remainingSeconds.set(0);
        this._activeTransaction.set(this.mapTransactionToCheckout(cancelled, current));
      },
      error: (err: unknown) => {
        this._cancelling.set(false);
        this._errorState.set(
          normalizeApiError(err, 'Không thể hủy đơn thanh toán này. Vui lòng thử lại.'),
        );
      },
    });
    this.trackSub(sub);
  }

  confirmMockPayment(): void {
    const current = this._activeTransaction();
    if (
      !current ||
      !current.is_mock_provider ||
      !this.mockConfirmEnabled() ||
      current.status !== 'PENDING' ||
      this._mockConfirming()
    ) {
      return;
    }

    this.lastAction = () => this.confirmMockPayment();
    this._mockConfirming.set(true);
    this._errorState.set(null);

    const sub = this.billingService.confirmMockCheckout(current.transaction_id).subscribe({
      next: (settlement) => {
        this._mockConfirming.set(false);
        this.stopTracking();
        this._remainingSeconds.set(0);
        const nextStatus = settlement.status || 'PAID';
        this._activeTransaction.set({ ...current, status: nextStatus });
        if (nextStatus === 'PAID' || nextStatus === 'COMPLETED') {
          this.refreshAuthSession();
        }
      },
      error: (err: unknown) => {
        this._mockConfirming.set(false);
        this._errorState.set(
          normalizeApiError(err, 'Không thể xác nhận giao dịch mô phỏng. Vui lòng thử lại.'),
        );
      },
    });
    this.trackSub(sub);
  }

  retryLastAction(): void {
    if (this.lastAction) {
      this.lastAction();
      return;
    }
    if (!this._config()) {
      this.loadConfig();
      return;
    }
    this.createOrRefreshCheckout();
  }

  resetError(): void {
    this._errorState.set(null);
  }

  private handleTransactionTracking(tx: CheckoutResponseDTO): void {
    if (tx.status === 'PAID' || tx.status === 'COMPLETED') {
      this.stopTracking();
      this._remainingSeconds.set(0);
      this.refreshAuthSession();
      return;
    }

    if (tx.status !== 'PENDING') {
      this.stopTracking();
      this._remainingSeconds.set(0);
      return;
    }

    const initialRemaining = this.computeRemainingSeconds(tx.expires_at);
    this._remainingSeconds.set(initialRemaining);
    if (initialRemaining === 0) {
      this.stopTracking();
      this._activeTransaction.set({ ...tx, status: 'EXPIRED' });
      return;
    }

    this.startCountdown(tx.expires_at);
    this.startPolling(tx.transaction_id);
  }

  private computeRemainingSeconds(expiresAtIso: string): number {
    const expiresMs = Date.parse(expiresAtIso);
    if (Number.isNaN(expiresMs)) {
      return 0;
    }
    return Math.max(0, Math.floor((expiresMs - Date.now()) / 1000));
  }

  private startCountdown(expiresAtIso: string): void {
    this.clearCountdown();
    this.countdownTimerId = setInterval(() => {
      const remaining = this.computeRemainingSeconds(expiresAtIso);
      this._remainingSeconds.set(remaining);
      if (remaining === 0) {
        this.stopTracking();
        const current = this._activeTransaction();
        if (current && current.status === 'PENDING') {
          this._activeTransaction.set({ ...current, status: 'EXPIRED' });
        }
      }
    }, COUNTDOWN_TICK_MS);
  }

  private startPolling(transactionId: string): void {
    this.clearPolling();
    this.pollTimerId = setInterval(() => {
      const current = this._activeTransaction();
      if (
        !current ||
        current.transaction_id !== transactionId ||
        current.status !== 'PENDING' ||
        this.pollInFlight
      ) {
        return;
      }

      this.pollInFlight = true;
      const sub = this.billingService.getTransaction(transactionId).subscribe({
        next: (latest) => {
          this.pollInFlight = false;
          this.pollSub = null;
          const activeNow = this._activeTransaction();
          if (
            !activeNow ||
            activeNow.transaction_id !== transactionId ||
            activeNow.status !== 'PENDING'
          ) {
            return;
          }
          const merged = this.mapTransactionToCheckout(latest, activeNow);
          this._activeTransaction.set(merged);
          if (merged.status !== 'PENDING') {
            this.stopTracking();
            this._remainingSeconds.set(0);
            if (merged.status === 'PAID' || merged.status === 'COMPLETED') {
              this.refreshAuthSession();
            }
          }
        },
        error: () => {
          this.pollInFlight = false;
          this.pollSub = null;
        },
      });
      this.pollSub = sub;
      this.trackSub(sub);
    }, POLL_INTERVAL_MS);
  }

  private stopTracking(): void {
    this.clearCountdown();
    this.clearPolling();
    this.pollInFlight = false;
  }

  private clearCountdown(): void {
    if (this.countdownTimerId !== null) {
      clearInterval(this.countdownTimerId);
      this.countdownTimerId = null;
    }
  }

  private clearPolling(): void {
    if (this.pollTimerId !== null) {
      clearInterval(this.pollTimerId);
      this.pollTimerId = null;
    }
    if (this.pollSub !== null) {
      this.pollSub.unsubscribe();
      this.pollSub = null;
    }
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

  private mapTransactionToCheckout(
    tx: PaymentTransactionDTO,
    previous?: CheckoutResponseDTO,
  ): CheckoutResponseDTO {
    const providerUpper = (tx.provider || '').toUpperCase();
    const isMock =
      previous?.is_mock_provider ??
      (providerUpper === 'MOCK' ||
        providerUpper === 'LOCAL_MOCK' ||
        Boolean(this.selectedMethodInfo()?.is_mock));

    return {
      transaction_id: tx.id,
      transaction_ref: tx.transaction_ref,
      plan_code: tx.plan_code,
      payment_method: tx.payment_method,
      amount_vnd: tx.amount_vnd,
      currency: tx.currency,
      status: tx.status,
      provider: tx.provider,
      gateway_provider: previous?.gateway_provider ?? tx.provider,
      checkout_url: tx.checkout_url ?? previous?.checkout_url ?? '',
      qr_code_url: tx.qr_code_url ?? previous?.qr_code_url ?? null,
      qr_code_data: tx.qr_code_data ?? previous?.qr_code_data ?? null,
      payment_instructions: tx.payment_instructions ?? previous?.payment_instructions ?? null,
      expires_at: tx.expires_at ?? previous?.expires_at ?? new Date().toISOString(),
      is_mock_provider: isMock,
      reused_pending: previous?.reused_pending ?? false,
    };
  }

  private trackSub(sub: Subscription): void {
    this.activeSubs.add(sub);
    sub.add(() => this.activeSubs.delete(sub));
  }
}
