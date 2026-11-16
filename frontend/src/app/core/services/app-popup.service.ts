import { Injectable, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

export type SystemPopupTone = 'info' | 'warn' | 'danger' | 'success' | 'upgrade';

export interface SystemPopupAction {
  readonly label: string;
  readonly routerLink?: string;
  readonly variant?: 'primary' | 'secondary' | 'danger';
  readonly handler?: () => void;
}

export interface SystemPopupConfig {
  readonly id?: string;
  readonly tone: SystemPopupTone;
  readonly badge?: string;
  readonly title: string;
  readonly message: string;
  readonly note?: string;
  readonly primaryAction: SystemPopupAction;
  readonly secondaryAction?: SystemPopupAction;
  readonly dismissible?: boolean;
}

export interface QuotaExhaustedPopupOptions {
  readonly onManualFallback?: () => void;
  readonly message?: string;
}

export interface BillingDowngradeNotificationInput {
  readonly id: string;
  readonly title: string;
  readonly content: string;
  readonly resource_url?: string | null;
}

const QUOTA_POPUP_COOLDOWN_MS = 3_000;
const DOWNGRADE_SEEN_DATE_STORAGE_KEY = 'ff_downgrade_popup_seen_date';

function getLocalDateKey(now: Date = new Date()): string {
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

@Injectable({
  providedIn: 'root',
})
export class AppPopupService {
  // Never inject HttpClient here: errorInterceptor and App root depend on this service.
  private readonly router = inject(Router, { optional: true });

  private readonly _activePopup = signal<SystemPopupConfig | null>(null);
  readonly activePopup = this._activePopup.asReadonly();

  private lastQuotaPopupAt = 0;

  open(config: SystemPopupConfig): void {
    this._activePopup.set({
      ...config,
      dismissible: config.dismissible ?? true,
    });
  }

  close(): void {
    this._activePopup.set(null);
  }

  confirmAction(action: SystemPopupAction): void {
    this.close();
    action.handler?.();
    if (action.routerLink && this.router) {
      void this.router.navigateByUrl(action.routerLink);
    }
  }

  showQuotaExhausted(options?: QuotaExhaustedPopupOptions): void {
    const now = Date.now();
    if (
      this._activePopup()?.id === 'quota-exhausted' ||
      (this.lastQuotaPopupAt > 0 && now - this.lastQuotaPopupAt < QUOTA_POPUP_COOLDOWN_MS)
    ) {
      return;
    }

    this.lastQuotaPopupAt = now;
    this.open({
      id: 'quota-exhausted',
      tone: 'upgrade',
      badge: '30/30 lượt · Gói Miễn phí',
      title: 'Bạn đã dùng hết lượt AI tháng này',
      message:
        options?.message?.trim() ||
        '30 lượt điều phối lịch học của gói Miễn phí đã được sử dụng hết. Bạn có thể nâng cấp Premium để mở khóa 300 lượt/tháng cùng trợ lý phân tích thói quen, hoặc tự lập lịch thủ công ngay.',
      note: 'Gói Premium mở khóa 300 lượt/tháng · Ưu tiên xử lý',
      primaryAction: {
        label: 'Nâng cấp Premium',
        routerLink: '/checkout',
        variant: 'primary',
      },
      secondaryAction: {
        label: 'Lập lịch thủ công',
        routerLink: options?.onManualFallback ? undefined : '/tasks',
        handler: options?.onManualFallback,
        variant: 'secondary',
      },
      dismissible: true,
    });
  }

  showBillingDowngradedOnceDaily(notification: BillingDowngradeNotificationInput): boolean {
    const todayKey = getLocalDateKey();
    const seenDate = this.readSeenDate();
    if (seenDate === todayKey) {
      return false;
    }

    this.writeSeenDate(todayKey);
    this.open({
      id: `billing-downgraded-${notification.id}`,
      tone: 'warn',
      badge: 'Gói dịch vụ',
      title: 'Gói Premium đã hết hạn',
      message:
        notification.content?.trim() ||
        'Tài khoản đã chuyển về gói Miễn phí. Các lộ trình dư (vượt quá 3 lộ trình hoạt động) đã được tạm dừng an toàn để bảo toàn dữ liệu.',
      primaryAction: {
        label: 'Gia hạn Premium',
        routerLink: '/checkout',
        variant: 'primary',
      },
      secondaryAction: {
        label: 'Xem lộ trình',
        routerLink: '/roadmaps',
        variant: 'secondary',
      },
      dismissible: true,
    });
    return true;
  }

  private readSeenDate(): string | null {
    if (typeof localStorage === 'undefined') {
      return null;
    }
    try {
      return localStorage.getItem(DOWNGRADE_SEEN_DATE_STORAGE_KEY);
    } catch {
      return null;
    }
  }

  private writeSeenDate(dateKey: string): void {
    if (typeof localStorage === 'undefined') {
      return;
    }
    try {
      localStorage.setItem(DOWNGRADE_SEEN_DATE_STORAGE_KEY, dateKey);
    } catch {
      // Ignore storage quota or private-mode restrictions cleanly.
    }
  }
}
