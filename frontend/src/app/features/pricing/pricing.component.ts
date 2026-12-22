import { AppIconComponent } from '../../shared/ui/app-icon/app-icon.component';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AuthService } from '../../core/services/auth.service';
import {
  BillingConfigResponseDTO,
  BillingService,
} from '../../core/services/billing.service';
import { FloatingNavbarComponent } from '../../shared/components/floating-navbar/floating-navbar.component';
import { LandingFooterComponent } from '../../shared/components/landing-footer/landing-footer.component';
import { formatVnd } from '../../shared/utils/currency.util';

export type BillingCycle = 'monthly' | 'annual';

export interface MatrixFeatureRow {
  name: string;
  freeValue: string;
  premiumValue: string;
  isCheckFree?: boolean;
  isCheckPremium?: boolean;
  isDashFree?: boolean;
}

export interface MatrixCategory {
  title: string;
  rows: MatrixFeatureRow[];
}

export interface PricingFaqItem {
  question: string;
  answer: string;
}

const DEFAULT_BILLING_CONFIG: BillingConfigResponseDTO = {
  release_mode: 'FREE_BETA',
  checkout_enabled: false,
  provider: 'none',
  status_message: 'FocusFlow đang trong giai đoạn Free Beta — gói Premium sẽ sớm mở bán.',
  available_methods: [],
  plans: [
    {
      plan_code: 'PREMIUM_MONTHLY',
      name: 'Premium Hàng Tháng',
      amount_vnd: 99000,
      currency: 'VND',
      billing_cycle: 'MONTHLY',
      duration_days: 30,
      ai_monthly_limit: 300,
      max_active_roadmaps: 15,
    },
    {
      plan_code: 'PREMIUM_YEARLY',
      name: 'Premium Hàng Năm',
      amount_vnd: 990000,
      currency: 'VND',
      billing_cycle: 'YEARLY',
      duration_days: 365,
      ai_monthly_limit: 300,
      max_active_roadmaps: 15,
    },
  ],
};

@Component({
  selector: 'app-pricing',
  standalone: true,
  imports: [AppIconComponent, FloatingNavbarComponent, LandingFooterComponent],
  templateUrl: './pricing.component.html',
  styleUrl: './pricing.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PricingComponent {
  protected readonly authService = inject(AuthService);
  private readonly billingService = inject(BillingService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  // Server-owned Billing Release Config (P1C)
  readonly billingConfig = signal<BillingConfigResponseDTO>(DEFAULT_BILLING_CONFIG);
  readonly releaseMode = computed(() => this.billingConfig().release_mode);
  readonly checkoutEnabled = computed(() => this.billingConfig().checkout_enabled);
  readonly billingStatusMessage = computed(() => this.billingConfig().status_message);

  readonly monthlyPlan = computed(
    () => this.billingConfig().plans.find((p) => p.plan_code === 'PREMIUM_MONTHLY') ?? null,
  );
  readonly yearlyPlan = computed(
    () => this.billingConfig().plans.find((p) => p.plan_code === 'PREMIUM_YEARLY') ?? null,
  );
  readonly selectedPremiumPlan = computed(() => this.billingCycle() === 'monthly' ? this.monthlyPlan() : this.yearlyPlan());
  readonly premiumAiMonthlyLimit = computed(
    () => this.selectedPremiumPlan()?.ai_monthly_limit ?? 300,
  );
  readonly premiumMaxActiveRoadmaps = computed(
    () => this.selectedPremiumPlan()?.max_active_roadmaps ?? 15,
  );

  // Logged-in user's active tier (null when unauthenticated)
  readonly currentUserTier = computed<'FREE' | 'PREMIUM' | null>(() => {
    if (!this.authService.isAuthenticated()) {
      return null;
    }
    const user =
      typeof this.authService.currentUser === 'function' ? this.authService.currentUser() : null;
    const rawTier = (user?.tier || 'FREE').toUpperCase();
    return rawTier === 'PREMIUM' || rawTier === 'PRO' ? 'PREMIUM' : 'FREE';
  });

  // Billing Cycle Signal
  readonly billingCycle = signal<BillingCycle>('monthly');

  // Mini-FAQ accordion state
  readonly faqOpenIndex = signal<number | null>(null);

  constructor() {
    if (!this.authService.isAuthenticated()) {
      this.authService.checkSession().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
    }
    this.billingService
      .getBillingConfig()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (config) => this.billingConfig.set(config),
        error: () => {
          // Fail-closed to honest FREE_BETA defaults if billing config endpoint is unreachable.
        },
      });
  }

  // Computed Pricing Labels (server-owned amounts with SRS v1.3 fallback defaults)
  readonly premiumMonthlyPrice = computed(() => {
    const plan = this.selectedPremiumPlan();
    if (!plan) return 'Tạm ngừng bán';
    if (plan.duration_days !== (this.billingCycle() === 'monthly' ? 30 : 365)) return formatVnd(plan.amount_vnd);
    const monthlyAmount = this.monthlyPlan()?.amount_vnd ?? 99000;
    const yearlyAmount = this.yearlyPlan()?.amount_vnd ?? 990000;
    if (this.billingCycle() === 'monthly') {
      return formatVnd(monthlyAmount);
    }
    return formatVnd(Math.round(yearlyAmount / 12));
  });

  readonly premiumBillingNote = computed(() => {
    const plan = this.selectedPremiumPlan();
    if (!plan) return '';
    if (plan.duration_days !== (this.billingCycle() === 'monthly' ? 30 : 365)) return `/ ${plan.duration_days} ngày`;
    const yearlyAmount = this.yearlyPlan()?.amount_vnd ?? 990000;
    return this.billingCycle() === 'monthly'
      ? '/ tháng (thanh toán từng tháng)'
      : `/ tháng (thanh toán ${formatVnd(yearlyAmount)} / năm)`;
  });

  readonly premiumCtaLabel = computed(() => {
    if (!this.selectedPremiumPlan()) return 'Gói đang ngừng bán';
    if (!this.checkoutEnabled()) {
      return 'Sắp ra mắt (Free Beta)';
    }
    if (this.currentUserTier() === 'PREMIUM') {
      return 'Gia hạn Premium ngay';
    }
    return 'Nâng cấp Premium ngay';
  });

  readonly transparencyNote = computed(() => {
    if (this.checkoutEnabled()) {
      return 'Thanh toán VietQR không gia hạn ẩn; tự do xuất hoặc xóa dữ liệu theo Luật BVDLCN 91/2025/QH15.';
    }
    return 'Không cần thẻ trong Free Beta; tự do xuất hoặc xóa toàn bộ dữ liệu theo Luật BVDLCN 91/2025/QH15.';
  });

  // 4 Feature Categories in Capability Matrix (aligned with live tier limits: only active roadmaps & AI quota differ)
  readonly capabilityMatrix = computed<readonly MatrixCategory[]>(() => [
    {
      title: 'Không gian học tập cốt lõi',
      rows: [
        {
          name: 'Lộ trình học song song',
          freeValue: 'Tối đa 3 lộ trình',
          premiumValue: `Tối đa ${this.premiumMaxActiveRoadmaps()} lộ trình`,
        },
        {
          name: 'Pomodoro, phiên nhanh & bấm giờ',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
        {
          name: '5 khung cảnh, 5 âm thanh & ghi chú',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
        {
          name: 'Đồng bộ Google Calendar & lịch .ics',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
      ],
    },
    {
      title: 'Điều phối AI & xếp lịch thông minh',
      rows: [
        {
          name: 'Hạn mức điều phối AI',
          freeValue: '30 lượt AI / tháng',
          premiumValue: `${this.premiumAiMonthlyLimit()} lượt AI / tháng`,
        },
        {
          name: 'Tạo lộ trình bám sát tài liệu',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
        {
          name: 'Xếp lịch giờ rảnh & duyệt bản nháp',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
        {
          name: 'Tạm dừng & tự nối tiếp lịch học',
          freeValue: 'Miễn phí (0 lượt AI)',
          premiumValue: 'Miễn phí (0 lượt AI)',
        },
      ],
    },
    {
      title: 'Kỷ luật thực thi & đánh giá năng lực',
      rows: [
        {
          name: 'Đúc kết cuối phiên (≥ 30 ký tự)',
          freeValue: 'Bắt buộc',
          premiumValue: 'Bắt buộc',
        },
        {
          name: 'Chế độ kiểm chứng kiến thức',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
        {
          name: 'Báo cáo tổng kết tuần / tháng AI',
          freeValue: 'Theo hạn mức 30 lượt',
          premiumValue: `Theo hạn mức ${this.premiumAiMonthlyLimit()} lượt`,
        },
        {
          name: 'Cảnh báo bài hoãn ≥ 3 lần',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
      ],
    },
    {
      title: 'Lưu trữ, đo lường & hỗ trợ',
      rows: [
        {
          name: 'Lịch sử tiến độ & hồ sơ năng lực',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
        {
          name: 'Xuất, xóa dữ liệu & bảo mật BVDLCN',
          freeValue: 'Toàn quyền & mã hóa',
          premiumValue: 'Toàn quyền & mã hóa',
        },
        {
          name: 'Hướng dẫn & hỗ trợ trong ứng dụng',
          freeValue: 'Đầy đủ',
          premiumValue: 'Đầy đủ',
        },
      ],
    },
  ]);

  // Mini-FAQ Data (dynamically aligned with Free Beta vs Paid Enabled)
  readonly miniFaqItems = computed<readonly PricingFaqItem[]>(() => {
    const monthlyLabel = formatVnd(this.monthlyPlan()?.amount_vnd ?? 99000);
    const yearlyLabel = formatVnd(this.yearlyPlan()?.amount_vnd ?? 990000);
    const isPaid = this.checkoutEnabled();

    return [
      {
        question: isPaid
          ? 'Tôi có thể thanh toán gói Premium bằng cách nào?'
          : 'Giai đoạn Free Beta của FocusFlow nghĩa là gì?',
        answer: isPaid
          ? 'Thanh toán trực tuyến qua VietQR từ mọi ứng dụng ngân hàng Việt Nam 24/7. Gói Premium kích hoạt tự động ngay sau khi xác nhận.'
          : 'Toàn bộ tính năng — gồm 3 lộ trình song song, 30 lượt AI / tháng, kiểm chứng và đồng bộ lịch — đều miễn phí. Thanh toán Premium sẽ mở sau thử nghiệm.',
      },
      {
        question: isPaid
          ? 'Tôi có thể đổi giữa gói tháng và gói năm không?'
          : 'Tôi có thể chọn gói tháng hoặc gói năm khi Premium mở bán?',
        answer: isPaid
          ? `Có. Chọn theo tháng (${monthlyLabel} / ${this.monthlyPlan()?.duration_days ?? 30} ngày) hoặc theo năm (${yearlyLabel} / ${this.yearlyPlan()?.duration_days ?? 365} ngày), không tự gia hạn ẩn. Gia hạn mới được cộng dồn vào hạn hiện tại.`
          : `Có. Khi mở bán, bạn tự chọn gói tháng (${monthlyLabel} / ${this.monthlyPlan()?.duration_days ?? 30} ngày) hoặc gói năm (${yearlyLabel} / ${this.yearlyPlan()?.duration_days ?? 365} ngày), không tự động gia hạn ẩn.`,
      },
      {
        question: 'Dữ liệu học tập có bị mất khi đổi gói không?',
        answer:
          'Không. Mọi lộ trình, ghi chú đúc kết (≥ 30 ký tự & ≥ 6 từ phân biệt) và lịch sử luôn thuộc về bạn. Bạn có thể tải toàn bộ dữ liệu trong Cài đặt.',
      },
      {
        question: 'Hạn mức AI và số lộ trình song song khác nhau thế nào?',
        answer: `Gói miễn phí gồm 30 lượt AI / tháng và 3 lộ trình song song; Premium nâng lên ${this.premiumAiMonthlyLimit()} lượt AI / tháng và ${this.premiumMaxActiveRoadmaps()} lộ trình. Đổi giờ rảnh hoặc tạm dừng lịch không tốn lượt AI.`,
      },
    ];
  });

  setBillingCycle(cycle: BillingCycle): void {
    this.billingCycle.set(cycle);
  }

  toggleFaq(index: number): void {
    this.faqOpenIndex.update((current) => (current === index ? null : index));
  }

  isFaqOpen(index: number): boolean {
    return this.faqOpenIndex() === index;
  }

  selectPlan(plan: 'free' | 'premium'): void {
    const isAuthed = this.authService.isAuthenticated();

    if (plan === 'free') {
      if (isAuthed) {
        void this.router.navigate([this.authService.defaultHomeRoute()]);
      } else {
        void this.router.navigate(['/sign-up']);
      }
      return;
    }

    if (!this.checkoutEnabled() || !this.selectedPremiumPlan()) {
      return;
    }

    const planCode = this.billingCycle() === 'annual' ? 'PREMIUM_YEARLY' : 'PREMIUM_MONTHLY';
    if (isAuthed) {
      void this.router.navigate(['/checkout'], { queryParams: { plan: planCode } });
    } else {
      void this.router.navigate(['/login'], {
        queryParams: { returnUrl: `/checkout?plan=${planCode}` },
      });
    }
  }
}
