import { Location } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  Clock,
  Compass,
  Copy,
  Home,
  LUCIDE_ICONS,
  LayoutDashboard,
  LogIn,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  ShieldAlert,
} from 'lucide-angular';
import { AuthService } from '../../core/services/auth.service';

export type ErrorPageCode = 403 | 404 | 500 | 503;

interface ErrorNavigationState {
  correlationId?: unknown;
  retryAfterSeconds?: unknown;
  source?: unknown;
  from?: unknown;
}

interface QuickLinkItem {
  readonly label: string;
  readonly path: string;
}

interface ErrorPageMeta {
  readonly code: ErrorPageCode;
  readonly icon: string;
  readonly badgeLabel: string;
  readonly badgeVariant: 'neutral' | 'warning' | 'error';
  readonly title: string;
  readonly description: string;
  readonly reassuringNote: string | null;
}

const VALID_ERROR_CODES = new Set<number>([403, 404, 500, 503]);

const AUTHENTICATED_QUICK_LINKS: readonly QuickLinkItem[] = [
  { label: 'Tổng quan', path: '/dashboard' },
  { label: 'Roadmap Hub', path: '/roadmaps' },
  { label: 'Thời khóa biểu', path: '/schedule' },
  { label: 'Hàng đợi Task', path: '/tasks' },
];

const GUEST_QUICK_LINKS: readonly QuickLinkItem[] = [
  { label: 'Trang chủ', path: '/' },
  { label: 'Tính năng', path: '/features' },
  { label: 'Bảng giá', path: '/pricing' },
];

function parseErrorCode(raw: unknown): ErrorPageCode {
  const numeric = typeof raw === 'number' ? raw : Number(raw);
  if (VALID_ERROR_CODES.has(numeric)) {
    return numeric as ErrorPageCode;
  }
  return 404;
}

function parseNonEmptyString(value: unknown): string | null {
  if (typeof value !== 'string') {
    return null;
  }
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function parsePositiveSeconds(value: unknown): number {
  const num = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(num) || num <= 0) {
    return 0;
  }
  return Math.ceil(num);
}

@Component({
  selector: 'ff-error-page',
  standalone: true,
  imports: [RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertCircle,
        ArrowLeft,
        ArrowRight,
        Check,
        Clock,
        Compass,
        Copy,
        Home,
        LayoutDashboard,
        LogIn,
        RefreshCw,
        ShieldAlert,
      }),
    },
  ],
  templateUrl: './error-page.component.html',
  styleUrl: './error-page.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ErrorPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly authService = inject(AuthService);
  private readonly destroyRef = inject(DestroyRef);

  private readonly routeData = toSignal(this.route.data, {
    initialValue: this.route.snapshot.data,
  });
  private readonly queryParams = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });

  readonly isAuthenticated = this.authService.isAuthenticated;

  readonly errorCode = computed<ErrorPageCode>(() =>
    parseErrorCode(this.routeData()['errorCode']),
  );

  private readonly historyState = computed<ErrorNavigationState>(() => {
    // Re-evaluate whenever route data or query params change
    this.routeData();
    this.queryParams();
    if (typeof window === 'undefined' || !window.history?.state) {
      return {};
    }
    const state = window.history.state as Record<string, unknown>;
    return {
      correlationId: state['correlationId'],
      retryAfterSeconds: state['retryAfterSeconds'],
      source: state['source'],
      from: state['from'],
    };
  });

  readonly source = computed<string | null>(
    () =>
      parseNonEmptyString(this.historyState().source) ??
      parseNonEmptyString(this.queryParams().get('source')),
  );

  readonly correlationId = computed<string | null>(
    () =>
      parseNonEmptyString(this.historyState().correlationId) ??
      parseNonEmptyString(this.queryParams().get('correlationId')),
  );

  readonly requestedPath = computed<string | null>(() => {
    const explicit =
      parseNonEmptyString(this.queryParams().get('from')) ??
      parseNonEmptyString(this.historyState().from);
    if (explicit) {
      return explicit;
    }

    const currentUrl = this.router.url.split('?')[0]?.split('#')[0] ?? '';
    if (
      currentUrl &&
      currentUrl !== '/403' &&
      currentUrl !== '/404' &&
      currentUrl !== '/500' &&
      currentUrl !== '/503'
    ) {
      return currentUrl;
    }
    return null;
  });

  readonly initialRetryAfterSeconds = computed<number>(() => {
    const fromState = parsePositiveSeconds(this.historyState().retryAfterSeconds);
    if (fromState > 0) {
      return fromState;
    }
    return parsePositiveSeconds(this.queryParams().get('retryAfter'));
  });

  readonly remainingSeconds = signal<number>(0);
  readonly copied = signal<boolean>(false);

  private countdownIntervalId: ReturnType<typeof setInterval> | null = null;
  private copyTimerId: ReturnType<typeof setTimeout> | null = null;

  readonly primaryCta = computed<{ label: string; link: string; icon: string }>(() => {
    if (!this.isAuthenticated()) {
      return { label: 'Về Trang chủ', link: '/', icon: 'home' };
    }
    return {
      label: this.authService.isAdmin() ? 'Về Admin Portal' : 'Về Tổng quan',
      link: this.authService.defaultHomeRoute(),
      icon: 'layout-dashboard',
    };
  });

  readonly quickLinks = computed<readonly QuickLinkItem[]>(() =>
    this.isAuthenticated() ? AUTHENTICATED_QUICK_LINKS : GUEST_QUICK_LINKS,
  );

  readonly canRetryNow = computed<boolean>(
    () => this.errorCode() !== 503 || this.remainingSeconds() <= 0,
  );

  readonly meta = computed<ErrorPageMeta>(() => {
    const code = this.errorCode();
    const isClientCrash = code === 500 && this.source() === 'client';

    switch (code) {
      case 403:
        return {
          code: 403,
          icon: 'shield-alert',
          badgeLabel: '403 · Giới hạn quyền',
          badgeVariant: 'warning',
          title: 'Bạn chưa có quyền vào trang này',
          description:
            'Tài khoản hiện tại không đủ quyền để mở khu vực này. Bạn có thể quay lại trang trước hoặc đăng nhập bằng tài khoản phù hợp.',
          reassuringNote: null,
        };
      case 500:
        return {
          code: 500,
          icon: 'alert-circle',
          badgeLabel: '500 · Sự cố tạm thời',
          badgeVariant: 'error',
          title: isClientCrash
            ? 'Trang vừa gặp lỗi hiển thị'
            : 'Hệ thống vừa gặp trục trặc nhỏ',
          description: isClientCrash
            ? 'Trình duyệt vừa gặp lỗi khi hiển thị trang này. Hãy tải lại trang để khôi phục phiên làm việc.'
            : 'Máy chủ FocusFlow đang gặp lỗi tạm thời khi xử lý yêu cầu của bạn.',
          reassuringNote: 'Dữ liệu học tập và tiến độ của bạn vẫn được bảo toàn.',
        };
      case 503:
        return {
          code: 503,
          icon: 'refresh-cw',
          badgeLabel: '503 · Bảo trì nhanh',
          badgeVariant: 'warning',
          title: 'FocusFlow đang nâng cấp nhẹ',
          description: 'Hệ thống đang được làm mới để mượt mà hơn.',
          reassuringNote: 'Toàn bộ lộ trình và tiến độ học tập của bạn vẫn được giữ nguyên vẹn.',
        };
      case 404:
      default:
        return {
          code: 404,
          icon: 'compass',
          badgeLabel: 'Lỗi 404',
          badgeVariant: 'neutral',
          title: 'Không tìm thấy trang này',
          description:
            'Có vẻ đường dẫn này đã được chuyển đi hoặc không còn tồn tại. Bạn có thể quay lại trang trước để tiếp tục việc học.',
          reassuringNote: null,
        };
    }
  });

  constructor() {
    effect(() => {
      const code = this.errorCode();
      const seconds = this.initialRetryAfterSeconds();
      this.stopCountdown();

      if (code !== 503 || seconds <= 0) {
        this.remainingSeconds.set(0);
        return;
      }

      const retryTargetMs = Date.now() + seconds * 1000;
      const syncRemaining = (): void => {
        const next = Math.max(0, Math.ceil((retryTargetMs - Date.now()) / 1000));
        this.remainingSeconds.set(next);
        if (next <= 0) {
          this.stopCountdown();
        }
      };

      syncRemaining();
      this.countdownIntervalId = setInterval(syncRemaining, 1000);
    });

    this.destroyRef.onDestroy(() => {
      this.stopCountdown();
      this.clearCopyTimer();
    });
  }

  goBack(): void {
    if (typeof window !== 'undefined' && window.history.length > 1) {
      this.location.back();
      return;
    }
    void this.router.navigateByUrl(this.primaryCta().link);
  }

  reloadPage(): void {
    if (typeof window !== 'undefined') {
      window.location.reload();
    }
  }

  retryService(): void {
    if (!this.canRetryNow()) {
      return;
    }
    const target = this.requestedPath();
    if (target && target.startsWith('/') && !target.startsWith('//')) {
      void this.router.navigateByUrl(target);
      return;
    }
    this.reloadPage();
  }

  copyCorrelationId(cid: string): void {
    const trimmed = cid.trim();
    if (!trimmed) {
      return;
    }

    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(trimmed).catch(() => undefined);
    }

    this.copied.set(true);
    this.clearCopyTimer();
    this.copyTimerId = setTimeout(() => {
      this.copied.set(false);
      this.copyTimerId = null;
    }, 2000);
  }

  private stopCountdown(): void {
    if (this.countdownIntervalId !== null) {
      clearInterval(this.countdownIntervalId);
      this.countdownIntervalId = null;
    }
  }

  private clearCopyTimer(): void {
    if (this.copyTimerId !== null) {
      clearTimeout(this.copyTimerId);
      this.copyTimerId = null;
    }
  }
}
