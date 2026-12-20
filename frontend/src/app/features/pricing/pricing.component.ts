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
  imports: [FloatingNavbarComponent, LandingFooterComponent],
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
      return 'Hỗ trợ thanh toán an toàn qua VietQR (PayOS — chuyển khoản ngân hàng 24/7); không tự động gia hạn ẩn và bạn luôn có thể xuất toàn bộ dữ liệu JSON hoặc xóa tài khoản theo Luật BVDLCN 91/2025/QH15 & NĐ 356/2025/NĐ-CP bất kỳ lúc nào.';
    }
    return 'Không yêu cầu thẻ thanh toán trong giai đoạn Free Beta; bạn luôn có thể xuất toàn bộ dữ liệu JSON hoặc xóa tài khoản theo Luật BVDLCN 91/2025/QH15 & NĐ 356/2025/NĐ-CP bất kỳ lúc nào.';
  });

  // 4 Feature Categories in Capability Matrix (SRS v1.3 / OS-02)
  readonly capabilityMatrix = computed<readonly MatrixCategory[]>(() => [
    {
      title: 'Không gian Học tập cốt lõi (Core Experience)',
      rows: [
        {
          name: 'Số lộ trình học tập đồng thời (ACTIVE)',
          freeValue: 'Tối đa 3 lộ trình',
          premiumValue: `Tối đa ${this.premiumMaxActiveRoadmaps()} lộ trình ACTIVE`,
        },
        {
          name: 'Study Workspace Studio & Pomodoro Zen',
          freeValue: 'Đầy đủ (MVS 10–15p)',
          premiumValue: 'Đầy đủ (MVS 10–15p)',
        },
        {
          name: 'Focus Chamber & Không gian âm thanh mộc',
          freeValue: '2 preset tiêu chuẩn',
          premiumValue: 'Trọn bộ 5 không gian âm thanh',
        },
        {
          name: 'Đồng bộ lịch WebCal RFC 5545 (.ics)',
          freeValue: '1 thiết bị',
          premiumValue: 'Đa thiết bị không giới hạn',
        },
      ],
    },
    {
      title: 'Trí tuệ Nhân tạo & Cổng Kiểm định (AI Reasoning & Verification)',
      rows: [
        {
          name: 'Hạn ngạch AI phân rã & cố vấn hàng tháng',
          freeValue: '30 lượt / tháng',
          premiumValue: `${this.premiumAiMonthlyLimit()} lượt / tháng`,
        },
        {
          name: 'Mô hình suy luận & 2-Stage SSE Streaming',
          freeValue: 'Tốc độ tiêu chuẩn',
          premiumValue: 'Ưu tiên băng thông cao, độ trễ thấp',
        },
        {
          name: 'Cổng kiểm định 3-Tier Validation Gate',
          freeValue: 'Đầy đủ 3 cấp',
          premiumValue: 'Đầy đủ 3 cấp',
        },
        {
          name: 'Động cơ thích ứng lịch tự động Domino Shift',
          freeValue: 'Tất định (0 AI quota)',
          premiumValue: 'Tất định + Ưu tiên dự phòng (0 AI quota)',
        },
      ],
    },
    {
      title: 'Môi trường Kỷ luật & Đo lường SRL (Self-Regulated Learning)',
      rows: [
        {
          name: 'Cổng nghiệm thu TakeawayGuard (≥ 20 ký tự)',
          freeValue: 'Bắt buộc',
          premiumValue: 'Bắt buộc',
        },
        {
          name: 'Chế độ thi cử & phản biện Prove Mode',
          freeValue: 'Cơ bản',
          premiumValue: 'Chuyên sâu không giới hạn',
        },
        {
          name: 'Báo cáo phản tỉnh AI tuần (Weekly AI Review)',
          freeValue: '—',
          premiumValue: 'Báo cáo nhận thức & khuyến nghị AI',
          isDashFree: true,
        },
        {
          name: 'Cầu dao cảnh báo trì hoãn STALLED (≥ 3 lần dời)',
          freeValue: 'Kích hoạt',
          premiumValue: 'Kích hoạt',
        },
      ],
    },
    {
      title: 'Lưu trữ, Đo lường & Hỗ trợ Chuyên biệt',
      rows: [
        {
          name: 'Lịch sử tiến độ & phân tích nhận thức',
          freeValue: '30 ngày gần nhất',
          premiumValue: 'Lưu trữ trọn đời',
        },
        {
          name: 'Quyền riêng tư & Bảo vệ dữ liệu (Luật BVDLCN 91/2025/QH15 & NĐ 356/2025/NĐ-CP)',
          freeValue: 'Xuất JSON, xóa tài khoản, rút lại đồng ý; Argon2id, HttpOnly JWT, Fernet (OAuth), TLS',
          premiumValue: 'Xuất JSON, xóa tài khoản, rút lại đồng ý; Argon2id, HttpOnly JWT, Fernet (OAuth), TLS',
        },
        {
          name: 'Kênh giải đáp kỹ thuật & hỗ trợ học thuật',
          freeValue: 'Cộng đồng Discord sinh viên',
          premiumValue: 'Hỗ trợ ưu tiên qua email & tài liệu chuyên sâu',
        },
      ],
    },
  ]);

  // Mini-FAQ Data (dynamically aligned with Free Beta vs Paid Enabled & SRS v1.3)
  readonly miniFaqItems = computed<readonly PricingFaqItem[]>(() => {
    const monthlyLabel = formatVnd(this.monthlyPlan()?.amount_vnd ?? 99000);
    const yearlyLabel = formatVnd(this.yearlyPlan()?.amount_vnd ?? 990000);
    const isPaid = this.checkoutEnabled();

    return [
      {
        question: isPaid
          ? 'Tôi có thể thanh toán gói Premium bằng những phương thức nào?'
          : 'FocusFlow hiện đang ở giai đoạn Free Beta nghĩa là gì?',
        answer: isPaid
          ? 'FocusFlow hỗ trợ thanh toán trực tuyến bảo mật qua VietQR (PayOS — chuyển khoản ngân hàng 24/7 từ mọi ứng dụng ngân hàng Việt Nam). Gói Premium được kích hoạt tự động ngay sau khi PayOS xác nhận.'
          : 'Trong giai đoạn Free Beta, toàn bộ tính năng cốt lõi của gói Miễn Phí (3 lộ trình ACTIVE, 30 lượt AI / tháng, Study Workspace, Domino Shift và xuất dữ liệu JSON) hoạt động hoàn toàn miễn phí. Cổng thanh toán gói Premium sẽ được mở khi hoàn tất giai đoạn thử nghiệm.',
      },
      {
        question: isPaid
          ? 'Tôi có thể gia hạn hoặc chuyển đổi giữa gói tháng và gói năm không?'
          : 'Tôi có thể chuyển đổi giữa gói tháng và gói năm khi Premium mở bán không?',
        answer: isPaid
          ? `Có. Bạn có thể chọn thanh toán linh hoạt theo tháng (${monthlyLabel} / ${this.monthlyPlan()?.duration_days ?? 30} ngày) hoặc theo năm (${yearlyLabel} / ${this.yearlyPlan()?.duration_days ?? 365} ngày) mà không bị tự động trừ tiền ẩn. Nếu tài khoản đang là Premium, thời hạn mới sẽ được cộng dồn tự động vào ngày hết hạn hiện tại.`
          : `Có. Khi cổng thanh toán gói Premium được kích hoạt, bạn có thể lựa chọn thanh toán linh hoạt theo tháng (${monthlyLabel} / tháng) hoặc theo năm (${yearlyLabel} / ${this.yearlyPlan()?.duration_days ?? 365} ngày) và không bị ràng buộc gia hạn ẩn.`,
      },
      {
        question: 'Dữ liệu học tập của tôi có bị mất khi thay đổi gói sử dụng không?',
        answer:
          'Không. Mọi lộ trình, ghi chú phiên học (TakeawayGuard ≥ 20 ký tự), lịch sử Pomodoro và dữ liệu tiến độ luôn thuộc quyền sở hữu của bạn. Bạn cũng có thể tải về toàn bộ bản sao lưu JSON bất kỳ lúc nào trong mục Cài đặt → Tài khoản & Bảo mật.',
      },
      {
        question: 'Hạn ngạch AI hàng tháng và giới hạn lộ trình ACTIVE được tính như thế nào?',
        answer: `Gói Miễn Phí cung cấp 30 lượt gọi AI / tháng và tối đa 3 lộ trình ACTIVE đồng thời. Gói Premium nâng lên ${this.premiumAiMonthlyLimit()} lượt gọi AI / tháng và tối đa ${this.premiumMaxActiveRoadmaps()} lộ trình ACTIVE (theo chuẩn SRS v1.3). Các thao tác dời lịch tất định Domino Shift không tiêu tốn hạn ngạch AI.`,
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
