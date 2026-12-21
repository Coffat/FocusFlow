import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { signal } from '@angular/core';
import { of } from 'rxjs';
import { PricingComponent } from './pricing.component';
import { AuthService, DefaultHomeRoute } from '../../core/services/auth.service';
import type { UserProfile } from '../../models/auth.interface';
import {
  BillingService,
  type BillingConfigResponseDTO,
  type CheckoutResponseDTO,
} from '../../core/services/billing.service';

describe('PricingComponent', () => {
  let component: PricingComponent;
  let fixture: ComponentFixture<PricingComponent>;
  let router: Router;
  let authServiceMock: {
    isAuthenticated: ReturnType<typeof signal<boolean>>;
    currentUser: ReturnType<typeof signal<UserProfile | null>>;
    defaultHomeRoute: ReturnType<typeof signal<DefaultHomeRoute>>;
    checkSession: ReturnType<typeof vi.fn>;
  };
  let billingServiceMock: {
    getBillingConfig: ReturnType<typeof vi.fn>;
    createCheckout: ReturnType<typeof vi.fn>;
    listTransactions: ReturnType<typeof vi.fn>;
  };

  const freeBetaConfig: BillingConfigResponseDTO = {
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

  const paidEnabledConfig: BillingConfigResponseDTO = {
    ...freeBetaConfig,
    release_mode: 'PAID_ENABLED',
    checkout_enabled: true,
    provider: 'PAYOS',
    status_message: 'Thanh toán Premium đang hoạt động.',
  };

  const mockCheckoutRes: CheckoutResponseDTO = {
    transaction_id: 'tx-123',
    transaction_ref: 'FF-2026-MOCK',
    plan_code: 'PREMIUM_MONTHLY',
    payment_method: 'VIETQR',
    amount_vnd: 99000,
    currency: 'VND',
    status: 'PENDING',
    provider: 'PAYOS',
    gateway_provider: 'PAYOS',
    checkout_url: 'https://pay.payos.vn/web/tx-123',
    qr_code_url: 'https://img.vietqr.io/image/970422-123456-compact2.png',
    qr_code_data: null,
    payment_instructions: null,
    expires_at: '2026-11-27T10:30:00Z',
    reused_pending: false,
  };

  function createComponent(config: BillingConfigResponseDTO = freeBetaConfig): void {
    billingServiceMock.getBillingConfig.mockReturnValue(of(config));
    fixture = TestBed.createComponent(PricingComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  }

  beforeEach(async () => {
    authServiceMock = {
      isAuthenticated: signal<boolean>(false),
      currentUser: signal<UserProfile | null>(null),
      defaultHomeRoute: signal<DefaultHomeRoute>('/dashboard'),
      checkSession: vi.fn().mockReturnValue(of(true)),
    };
    billingServiceMock = {
      getBillingConfig: vi.fn().mockReturnValue(of(freeBetaConfig)),
      createCheckout: vi.fn().mockReturnValue(of(mockCheckoutRes)),
      listTransactions: vi.fn().mockReturnValue(of([])),
    };

    await TestBed.configureTestingModule({
      imports: [PricingComponent],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: authServiceMock },
        { provide: BillingService, useValue: billingServiceMock },
      ],
    }).compileComponents();

    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockImplementation(() => Promise.resolve(true));
    createComponent(freeBetaConfig);
  });

  it('should create and render server-owned prices, entitlements, and FREE_BETA banner by default', () => {
    expect(component).toBeTruthy();
    expect(component.billingCycle()).toBe('monthly');
    expect(component.premiumMonthlyPrice()).toBe('99.000đ');
    expect(component.checkoutEnabled()).toBe(false);

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="pricing-tier-free"] h2')?.textContent?.trim()).toBe('Gói Miễn Phí (Free)');
    expect(el.querySelector('[data-testid="pricing-tier-premium"] h2')?.textContent?.trim()).toBe('Gói Nâng Cao (Premium)');
    expect(el.textContent).toContain('99.000đ');
    expect(el.textContent).toContain('300 lượt AI / tháng');
    expect(el.textContent).toContain('Tối đa 15 lộ trình song song');

    const betaBanner = el.querySelector('[data-testid="billing-free-beta-banner"]');
    expect(betaBanner?.textContent).toContain(freeBetaConfig.status_message);

    const premiumBtn = el.querySelector(
      '[data-testid="pricing-select-premium-btn"]',
    ) as HTMLButtonElement;
    expect(premiumBtn.disabled).toBe(true);
    expect(premiumBtn.textContent).toContain('Sắp ra mắt (Free Beta)');
  });

  it('should block checkout navigation in FREE_BETA mode', () => {
    authServiceMock.isAuthenticated.set(true);
    component.selectPlan('premium');
    fixture.detectChanges();

    expect(router.navigate).not.toHaveBeenCalled();
    expect(billingServiceMock.createCheckout).not.toHaveBeenCalled();
  });

  it('should toggle billing cycle and update displayed server-owned prices', () => {
    component.setBillingCycle('annual');
    fixture.detectChanges();

    expect(component.billingCycle()).toBe('annual');
    expect(component.premiumMonthlyPrice()).toBe('82.500đ');

    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('82.500đ');
    expect(el.textContent).toContain('990.000đ / năm');

    component.setBillingCycle('monthly');
    fixture.detectChanges();

    expect(component.billingCycle()).toBe('monthly');
    expect(component.premiumMonthlyPrice()).toBe('99.000đ');
  });

  it('should redirect unauthenticated user to /login with returnUrl on selectPlan(premium) when PAID_ENABLED', () => {
    createComponent(paidEnabledConfig);
    authServiceMock.isAuthenticated.set(false);

    component.selectPlan('free');
    expect(router.navigate).toHaveBeenCalledWith(['/sign-up']);

    component.setBillingCycle('annual');
    component.selectPlan('premium');
    expect(router.navigate).toHaveBeenCalledWith(['/login'], {
      queryParams: { returnUrl: '/checkout?plan=PREMIUM_YEARLY' },
    });
  });

  it('should navigate authenticated user directly to /checkout with selected plan when PAID_ENABLED', () => {
    createComponent(paidEnabledConfig);
    authServiceMock.isAuthenticated.set(true);

    component.selectPlan('free');
    expect(router.navigate).toHaveBeenCalledWith(['/dashboard']);

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="billing-free-beta-banner"]')).toBeNull();
    const premiumBtn = el.querySelector(
      '[data-testid="pricing-select-premium-btn"]',
    ) as HTMLButtonElement;
    expect(premiumBtn.disabled).toBe(false);

    component.selectPlan('premium');
    expect(router.navigate).toHaveBeenCalledWith(['/checkout'], {
      queryParams: { plan: 'PREMIUM_MONTHLY' },
    });

    component.setBillingCycle('annual');
    component.selectPlan('premium');
    expect(router.navigate).toHaveBeenCalledWith(['/checkout'], {
      queryParams: { plan: 'PREMIUM_YEARLY' },
    });
  });

  it('should toggle mini-faq accordion items', () => {
    expect(component.faqOpenIndex()).toBeNull();
    component.toggleFaq(0);
    expect(component.isFaqOpen(0)).toBe(true);
    component.toggleFaq(0);
    expect(component.isFaqOpen(0)).toBe(false);
  });

  it('should render capability matrix with 4 categories and honest tier parity', () => {
    expect(component.capabilityMatrix().length).toBe(4);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Không gian học tập cốt lõi');
    expect(el.textContent).toContain('Lưu trữ, đo lường & hỗ trợ');
    expect(el.textContent).toContain('≥ 30 ký tự & ≥ 6 từ phân biệt');
    expect(el.textContent).not.toContain('TakeawayGuard (≥ 20 ký tự)');
    expect(el.textContent).not.toContain('SRS v1.3');
    expect(el.textContent).not.toContain('Mode A/B');
    expect(el.textContent).not.toContain('Domino Shift');
    expect(el.textContent).not.toContain('Prove Mode');
    expect(el.textContent).not.toContain('OAuth2');
    expect(el.textContent).not.toContain('WebCal');
    expect(el.textContent).not.toContain('Backlog');
    expect(el.textContent).not.toContain('1 thiết bị');
    expect(el.textContent).not.toContain('30 ngày gần nhất');
  });

  it('should render server-provided premium features only in the Premium card and never leak into Free card', () => {
    const configWithFeatures: BillingConfigResponseDTO = {
      ...paidEnabledConfig,
      plans: paidEnabledConfig.plans.map((plan) =>
        plan.plan_code === 'PREMIUM_MONTHLY'
          ? { ...plan, features: ['Đặc quyền kiểm thử Premium riêng'] }
          : plan,
      ),
    };
    createComponent(configWithFeatures);

    const el = fixture.nativeElement as HTMLElement;
    const freeCard = el.querySelector('[data-testid="pricing-tier-free"]');
    const premiumCard = el.querySelector('[data-testid="pricing-tier-premium"]');
    expect(freeCard?.textContent).not.toContain('Đặc quyền kiểm thử Premium riêng');
    expect(premiumCard?.textContent).toContain('Đặc quyền kiểm thử Premium riêng');
  });

  it('should highlight current active tier badge for logged-in users and never render legacy checkout modal', () => {
    authServiceMock.isAuthenticated.set(true);
    authServiceMock.currentUser.set({
      id: 'u-1',
      email: 'learner@focusflow.edu.vn',
      fullName: 'Minh',
      role: 'learner',
      tier: 'PREMIUM',
      createdAt: '2026-01-01T00:00:00Z',
    });
    createComponent(paidEnabledConfig);

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="billing-checkout-modal"]')).toBeNull();
    expect(el.querySelector('[data-testid="pricing-current-tier-premium"]')).toBeTruthy();
    expect(
      el.querySelector('[data-testid="pricing-select-premium-btn"]')?.textContent,
    ).toContain('Gia hạn Premium ngay');

    const faqBtn = el.querySelector('#pricing-faq-btn-0') as HTMLButtonElement;
    expect(faqBtn?.getAttribute('aria-controls')).toBe('pricing-faq-panel-0');
  });
});
