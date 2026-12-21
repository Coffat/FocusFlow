import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { of, throwError } from 'rxjs';
import { AppNavbarComponent } from './app-navbar.component';
import { AuthService } from '../../../core/services/auth.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import {
  NotificationService,
  type NotificationItemDTO,
} from '../../../core/services/notification.service';

describe('AppNavbarComponent', () => {
  let component: AppNavbarComponent;
  let fixture: ComponentFixture<AppNavbarComponent>;
  let router: Router;
  let mockAuthService: {
    currentUser: ReturnType<typeof signal<any>>;
    logout: ReturnType<typeof vi.fn>;
  };
  let mockNotificationService: {
    items: ReturnType<typeof signal<NotificationItemDTO[]>>;
    unreadCount: ReturnType<typeof signal<number>>;
    loading: ReturnType<typeof signal<boolean>>;
    error: ReturnType<typeof signal<string | null>>;
    loadNotifications: ReturnType<typeof vi.fn>;
    markRead: ReturnType<typeof vi.fn>;
    markAllRead: ReturnType<typeof vi.fn>;
  };

  const mockUser = {
    id: 'u1',
    email: 'hoang@focusflow.ai',
    fullName: 'Minh Hoàng',
    role: 'learner' as const,
    tier: 'PRO',
    isActive: true,
    aiCreditsRemaining: 100,
    totalStudyMinutes: 240,
    currentStreakDays: 5,
    createdAt: '2026-01-01',
  };

  beforeEach(async () => {
    mockAuthService = {
      currentUser: signal(mockUser),
      logout: vi.fn(),
    };
    mockNotificationService = {
      items: signal<NotificationItemDTO[]>([]),
      unreadCount: signal<number>(0),
      loading: signal<boolean>(false),
      error: signal<string | null>(null),
      loadNotifications: vi.fn(),
      markRead: vi.fn().mockImplementation((id: string) =>
        of({
          id,
          notification_type: 'SCHEDULE_APPLIED',
          title: 'Lịch học mới',
          content: 'Đã áp dụng lịch học.',
          resource_url: '/schedule',
          is_read: true,
          read_at: '2026-11-21T09:15:00Z',
          created_at: '2026-11-21T09:00:00Z',
        }),
      ),
      markAllRead: vi.fn().mockReturnValue(of({ updated_count: 1 })),
    };

    await TestBed.configureTestingModule({
      imports: [AppNavbarComponent],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: mockAuthService },
        { provide: NotificationService, useValue: mockNotificationService },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(AppNavbarComponent);
    component = fixture.componentInstance;
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigate').mockResolvedValue(true);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    fixture.detectChanges();
  });

  it('khởi tạo thành công AppNavbarComponent', () => {
    expect(component).toBeTruthy();
  });

  it('hiển thị thương hiệu FocusFlow và khẩu hiệu', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector<HTMLImageElement>('a[aria-label="FocusFlow Home"] img')?.getAttribute('src')).toBe('assets/logo.svg');
    expect(el.querySelector('.brand-title')?.textContent).toContain('FocusFlow');
    expect(el.textContent).toContain('Plan Smarter • Do Better');
  });

  it('hiển thị đủ 5 tab điều hướng chính', () => {
    expect(component.navItems.length).toBe(5);
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Tổng quan');
    expect(el.textContent).toContain('Roadmap Hub');
    expect(el.textContent).toContain('Thời khóa biểu');
    expect(el.textContent).toContain('Hàng đợi Task');
    expect(el.textContent).toContain('Báo cáo');
  });

  it('hiển thị chữ viết tắt họ tên người dùng chính xác', () => {
    expect(component.userInitials()).toBe('MH');
    expect(component.userDisplayName()).toBe('Minh Hoàng');
    expect(component.userEmail()).toBe('hoang@focusflow.ai');
    expect(component.userTier()).toBe('PRO');
    expect(component.userRole()).toBe('learner');
  });

  it('xử lý đúng fallback khi người dùng không có fullName hoặc chưa đăng nhập', () => {
    mockAuthService.currentUser.set({
      id: 'u2',
      email: 'alex@example.com',
      fullName: '',
      role: 'user',
      tier: 'free',
      createdAt: '2026-01-01',
    });
    fixture.detectChanges();
    expect(component.userDisplayName()).toBe('alex');
    expect(component.userInitials()).toBe('AL');
    expect(component.userTier()).toBe('FREE');

    mockAuthService.currentUser.set(null);
    fixture.detectChanges();
    expect(component.userDisplayName()).toBe('Người học');
    expect(component.userInitials()).toBe('NH');
    expect(component.userEmail()).toBe('');
    expect(component.userTier()).toBe('FREE');
    expect(component.userRole()).toBe('user');
  });

  it('không còn hiển thị nút Tìm nhanh trên Navbar', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).not.toContain('Tìm nhanh');
  });

  it('hiển thị vòng halo Premium và huy hiệu vương miện trên avatar khi là Premium, và khung thường khi là Free', () => {
    const el = fixture.nativeElement as HTMLElement;

    // Default mockUser has tier: PRO -> premium halo + crown
    expect(el.querySelector('[data-testid="navbar-avatar-ring"]')?.classList.contains('avatar-ring--premium')).toBe(
      true,
    );
    expect(el.querySelector('[data-testid="navbar-avatar-crown"]')).toBeTruthy();
    expect(el.querySelector('.user-profile-button')?.getAttribute('data-tier')).toBe('premium');

    // Switch to FREE -> standard avatar frame, no crown
    mockAuthService.currentUser.set({
      ...mockUser,
      tier: 'FREE',
    });
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="navbar-avatar-ring"]')?.classList.contains('avatar-ring--free')).toBe(true);
    expect(el.querySelector('[data-testid="navbar-avatar-crown"]')).toBeNull();
    expect(el.querySelector('.user-profile-button')?.getAttribute('data-tier')).toBe('free');
  });

  it('toggle và đóng User Menu chuẩn xác', () => {
    expect(component.isUserMenuOpen()).toBe(false);

    component.toggleUserMenu();
    expect(component.isUserMenuOpen()).toBe(true);

    component.closeUserMenu();
    expect(component.isUserMenuOpen()).toBe(false);
  });

  it('toggle và đóng Mobile Menu chuẩn xác', () => {
    expect(component.isMobileMenuOpen()).toBe(false);

    component.toggleMobileMenu();
    expect(component.isMobileMenuOpen()).toBe(true);

    component.closeMobileMenu();
    expect(component.isMobileMenuOpen()).toBe(false);
  });

  it('đảm bảo đóng menu còn lại khi mở menu khác', () => {
    component.toggleMobileMenu();
    expect(component.isMobileMenuOpen()).toBe(true);

    component.toggleUserMenu();
    expect(component.isUserMenuOpen()).toBe(true);
    expect(component.isMobileMenuOpen()).toBe(false);

    component.toggleMobileMenu();
    expect(component.isMobileMenuOpen()).toBe(true);
    expect(component.isUserMenuOpen()).toBe(false);
  });

  it('đóng các menu khi bấm phím Escape', () => {
    component.toggleUserMenu();
    component.toggleMobileMenu();
    expect(component.isMobileMenuOpen()).toBe(true);

    component.onEscapePress();
    expect(component.isUserMenuOpen()).toBe(false);
    expect(component.isMobileMenuOpen()).toBe(false);
  });

  it('thực hiện logout đầy đủ, bắn toast info và điều hướng về trang sign-in', () => {
    const appToast = TestBed.inject(AppToastService);
    const infoSpy = vi.spyOn(appToast, 'info');
    component.toggleUserMenu();
    expect(component.isUserMenuOpen()).toBe(true);

    component.onLogout();
    expect(component.isUserMenuOpen()).toBe(false);
    expect(mockAuthService.logout).toHaveBeenCalled();
    expect(infoSpy).toHaveBeenCalledWith(
      'Đã đăng xuất',
      'Phiên làm việc của bạn đã kết thúc an toàn.',
    );
    expect(router.navigate).toHaveBeenCalledWith(['/sign-in']);
  });

  describe('FE-MOCK-08: Trung tâm thông báo trên Navbar Bell', () => {
    it('tự động tải thông báo khi người dùng đã đăng nhập và hiển thị unread badge', () => {
      expect(mockNotificationService.loadNotifications).toHaveBeenCalledTimes(1);

      mockNotificationService.unreadCount.set(3);
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      const badge = el.querySelector('[data-testid="notification-unread-badge"]');
      expect(badge?.textContent?.trim()).toBe('3');
    });

    it('mở popover thông báo, hiển thị danh sách và gọi markRead + điều hướng khi bấm item chưa đọc', () => {
      const unreadItem: NotificationItemDTO = {
        id: 'notif-1',
        notification_type: 'SCHEDULE_APPLIED',
        title: 'Lịch học chính thức đã được áp dụng',
        content: 'Lộ trình TypeScript đã sẵn sàng.',
        resource_url: '/schedule',
        is_read: false,
        read_at: null,
        created_at: '2026-11-21T09:00:00Z',
      };
      mockNotificationService.items.set([unreadItem]);
      mockNotificationService.unreadCount.set(1);

      const el = fixture.nativeElement as HTMLElement;
      const bellBtn = el.querySelector('[data-testid="notification-bell-btn"]') as HTMLButtonElement;
      bellBtn.click();
      fixture.detectChanges();

      expect(el.querySelector('[data-testid="notification-popover"]')).toBeTruthy();
      const itemBtn = el.querySelector('[data-testid="notification-item"]') as HTMLButtonElement;
      expect(itemBtn.textContent).toContain('Lịch học chính thức đã được áp dụng');

      itemBtn.click();
      fixture.detectChanges();

      expect(mockNotificationService.markRead).toHaveBeenCalledWith('notif-1');
      expect(component.isNotificationsOpen()).toBe(false);
      expect(router.navigateByUrl).toHaveBeenCalledWith('/schedule');
    });

    it('gọi markAllRead và bắn toast success khi nhấn nút Đánh dấu tất cả đã đọc', () => {
      const appToast = TestBed.inject(AppToastService);
      const successSpy = vi.spyOn(appToast, 'success');
      mockNotificationService.unreadCount.set(2);
      component.toggleNotifications();
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      const markAllBtn = el.querySelector('[data-testid="notification-mark-all-btn"]') as HTMLButtonElement;
      markAllBtn.click();

      expect(mockNotificationService.markAllRead).toHaveBeenCalledTimes(1);
      expect(successSpy).toHaveBeenCalledWith(
        'Đã đánh dấu tất cả đã đọc',
        'Tất cả thông báo của bạn đã được cập nhật trạng thái.',
      );
    });

    it('hiển thị toast lỗi qua AppToastService khi markAllRead hoặc markRead thất bại', () => {
      const appToast = TestBed.inject(AppToastService);
      const fromApiErrorSpy = vi.spyOn(appToast, 'fromApiError');

      mockNotificationService.unreadCount.set(2);
      mockNotificationService.markAllRead.mockReturnValueOnce(
        throwError(() => new HttpErrorResponse({ status: 500, statusText: 'Server Error' })),
      );

      component.onMarkAllRead();
      expect(component.markingAllRead()).toBe(false);
      expect(fromApiErrorSpy).toHaveBeenCalled();

      fromApiErrorSpy.mockClear();
      mockNotificationService.markRead.mockReturnValueOnce(
        throwError(() => new HttpErrorResponse({ status: 500, statusText: 'Server Error' })),
      );
      component.onNotificationClick({
        id: 'notif-fail',
        notification_type: 'SCHEDULE_APPLIED',
        title: 'Test',
        content: 'Test',
        resource_url: null,
        is_read: false,
        read_at: null,
        created_at: '2026-11-21T09:00:00Z',
      });
      expect(fromApiErrorSpy).toHaveBeenCalled();
    });

    it('hiển thị trạng thái lỗi và nút Thử lại khi tải thông báo thất bại', () => {
      mockNotificationService.error.set('Không thể tải thông báo. Vui lòng thử lại.');
      component.toggleNotifications();
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      expect(el.querySelector('[data-testid="notification-error"]')?.textContent).toContain(
        'Không thể tải thông báo. Vui lòng thử lại.',
      );

      mockNotificationService.loadNotifications.mockClear();
      const retryBtn = el.querySelector('[data-testid="notification-retry-btn"]') as HTMLButtonElement;
      retryBtn.click();
      expect(mockNotificationService.loadNotifications).toHaveBeenCalledTimes(1);
    });

    it('hiển thị nhãn phân loại thông báo theo notification_type và liên kết Xem tất cả thông báo tới /notifications', () => {
      const overdueItem: NotificationItemDTO = {
        id: 'notif-overdue',
        notification_type: 'OVERDUE_TASK',
        title: 'Task sắp quá hạn',
        content: 'Hãy hoàn thành bài tập Angular.',
        resource_url: '/tasks',
        is_read: false,
        read_at: null,
        created_at: new Date().toISOString(),
      };
      mockNotificationService.items.set([overdueItem]);
      mockNotificationService.unreadCount.set(1);

      component.toggleNotifications();
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      const typeBadge = el.querySelector('[data-testid="notification-type-badge"]');
      expect(typeBadge?.textContent?.trim()).toBe('Quá hạn');

      const unreadPill = el.querySelector('[data-testid="notification-popover-unread-pill"]');
      expect(unreadPill?.textContent?.trim()).toBe('1 chưa đọc');
      expect(el.querySelector('[data-testid="notification-item-unread-dot"]')).toBeTruthy();

      const viewAllLink = el.querySelector<HTMLAnchorElement>(
        '[data-testid="notification-view-all-link"]',
      );
      expect(viewAllLink).toBeTruthy();
      expect(viewAllLink?.textContent).toContain('Xem tất cả thông báo');
      expect(viewAllLink?.getAttribute('href')).toBe('/notifications');

      viewAllLink?.click();
      fixture.detectChanges();
      expect(component.isNotificationsOpen()).toBe(false);
    });
  });

  describe('Upgrade & Billing entry points trên Navbar, User Dropdown và Mobile Menu', () => {
    it('hiển thị nút Nâng cấp (navbar-upgrade-btn) tới /checkout cho người dùng Free và ẩn Premium badge', () => {
      mockAuthService.currentUser.set({
        ...mockUser,
        tier: 'FREE',
      });
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      expect(component.isPremium()).toBe(false);
      const upgradeLink = el.querySelector<HTMLAnchorElement>('[data-testid="navbar-upgrade-btn"]');
      expect(upgradeLink).toBeTruthy();
      expect(upgradeLink?.getAttribute('href')).toBe('/checkout');
      expect(upgradeLink?.getAttribute('aria-label')).toBeTruthy();
      expect(el.querySelector('[data-testid="navbar-premium-badge"]')).toBeNull();
    });

    it('ẩn cả nút Nâng cấp lẫn nút Pro trên top navbar cho người dùng Premium/Pro, giữ nguyên avatar crown và badge Pro trong dropdown', () => {
      for (const tier of ['PREMIUM', 'PRO'] as const) {
        mockAuthService.currentUser.set({
          ...mockUser,
          tier,
        });
        fixture.detectChanges();

        const el = fixture.nativeElement as HTMLElement;
        expect(component.isPremium()).toBe(true);
        expect(el.querySelector('[data-testid="navbar-upgrade-btn"]')).toBeNull();
        expect(el.querySelector('[data-testid="navbar-premium-badge"]')).toBeNull();
        expect(
          el.querySelector('[data-testid="navbar-avatar-ring"]')?.classList.contains('avatar-ring--premium'),
        ).toBe(true);
        expect(el.querySelector('[data-testid="navbar-avatar-crown"]')).toBeTruthy();

        if (!component.isUserMenuOpen()) {
          component.toggleUserMenu();
          fixture.detectChanges();
        }
        const proTierBadge = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-tier-badge"]');
        expect(proTierBadge?.textContent?.trim()).toBe('Pro');
        expect(proTierBadge?.getAttribute('href')).toBe('/settings?tab=billing');

        const proBillingLink = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-billing-link"]');
        expect(proBillingLink?.getAttribute('href')).toBe('/settings?tab=billing');
      }
    });

    it('hiển thị mục Gói dịch vụ & Thanh toán và huy hiệu hạng gói có thể nhấn trong User Dropdown', () => {
      mockAuthService.currentUser.set({
        ...mockUser,
        tier: 'FREE',
      });
      component.toggleUserMenu();
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      const billingLink = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-billing-link"]');
      expect(billingLink).toBeTruthy();
      expect(billingLink?.textContent).toContain('Gói dịch vụ & Thanh toán');
      expect(billingLink?.getAttribute('href')).toBe('/checkout');

      const tierBadge = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-tier-badge"]');
      expect(tierBadge).toBeTruthy();
      expect(tierBadge?.textContent?.trim()).toBe('Free');
      expect(tierBadge?.getAttribute('href')).toBe('/checkout');

      billingLink?.click();
      fixture.detectChanges();
      expect(component.isUserMenuOpen()).toBe(false);

      // Premium user tier badge and billing link point to /settings?tab=billing
      mockAuthService.currentUser.set({
        ...mockUser,
        tier: 'PRO',
      });
      component.toggleUserMenu();
      fixture.detectChanges();

      const proTierBadge = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-tier-badge"]');
      expect(proTierBadge?.textContent?.trim()).toBe('Pro');
      expect(proTierBadge?.getAttribute('href')).toBe('/settings?tab=billing');

      const proBillingLink = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-billing-link"]');
      expect(proBillingLink?.getAttribute('href')).toBe('/settings?tab=billing');
    });

    it('hiển thị liên kết nâng cấp/thanh toán đúng theo hạng gói trong Mobile Menu và đóng menu khi nhấn', () => {
      mockAuthService.currentUser.set({
        ...mockUser,
        tier: 'FREE',
      });
      component.toggleMobileMenu();
      fixture.detectChanges();

      const el = fixture.nativeElement as HTMLElement;
      const freeMobileBillingLink = el.querySelector<HTMLAnchorElement>(
        '[data-testid="mobile-menu-billing-link"]',
      );
      expect(freeMobileBillingLink).toBeTruthy();
      expect(freeMobileBillingLink?.textContent).toContain('Nâng cấp Premium');
      expect(freeMobileBillingLink?.getAttribute('href')).toBe('/checkout');
      expect(freeMobileBillingLink?.className).toContain('bg-[var(--warning-soft)]');

      freeMobileBillingLink?.click();
      fixture.detectChanges();
      expect(component.isMobileMenuOpen()).toBe(false);

      // Premium user sees calm neutral link pointing to /settings?tab=billing
      mockAuthService.currentUser.set({
        ...mockUser,
        tier: 'PREMIUM',
      });
      component.toggleMobileMenu();
      fixture.detectChanges();

      const proMobileBillingLink = el.querySelector<HTMLAnchorElement>(
        '[data-testid="mobile-menu-billing-link"]',
      );
      expect(proMobileBillingLink).toBeTruthy();
      expect(proMobileBillingLink?.textContent).toContain('Gói dịch vụ & Thanh toán');
      expect(proMobileBillingLink?.getAttribute('href')).toBe('/settings?tab=billing');
      expect(proMobileBillingLink?.className).not.toContain('bg-[var(--warning-soft)]');

      proMobileBillingLink?.click();
      fixture.detectChanges();
      expect(component.isMobileMenuOpen()).toBe(false);
    });
  });

  describe('Admin role navigation, badge & Admin Portal entry points', () => {
    it('nhận diện role ADMIN (uppercase), hiển thị badge Admin, logo trỏ /admin và hiển thị liên kết Admin Portal', () => {
      mockAuthService.currentUser.set({
        ...mockUser,
        role: 'ADMIN',
        tier: 'FREE',
      });
      component.toggleUserMenu();
      fixture.detectChanges();

      expect(component.isAdmin()).toBe(true);
      expect(component.userRole()).toBe('admin');
      expect(component.homeRoute()).toBe('/admin');

      const el = fixture.nativeElement as HTMLElement;
      const homeLogoLink = el.querySelector<HTMLAnchorElement>('a[aria-label="FocusFlow Home"]');
      expect(homeLogoLink?.getAttribute('href')).toBe('/admin');

      const tierBadge = el.querySelector<HTMLAnchorElement>('[data-testid="user-menu-tier-badge"]');
      expect(tierBadge?.textContent?.trim()).toBe('Admin');
      expect(tierBadge?.getAttribute('href')).toBe('/admin');

      const adminPortalLink = el.querySelector<HTMLAnchorElement>(
        '[data-testid="user-menu-admin-portal-link"]',
      );
      expect(adminPortalLink).toBeTruthy();
      expect(adminPortalLink?.textContent).toContain('Admin Portal');
      expect(adminPortalLink?.getAttribute('href')).toBe('/admin');

      adminPortalLink?.click();
      fixture.detectChanges();
      expect(component.isUserMenuOpen()).toBe(false);

      component.toggleMobileMenu();
      fixture.detectChanges();
      const mobileAdminLink = el.querySelector<HTMLAnchorElement>(
        '[data-testid="mobile-menu-admin-portal-link"]',
      );
      expect(mobileAdminLink).toBeTruthy();
      expect(mobileAdminLink?.getAttribute('href')).toBe('/admin');
    });

    it('ẩn liên kết Admin Portal và trỏ logo về /dashboard đối với LEARNER', () => {
      mockAuthService.currentUser.set({
        ...mockUser,
        role: 'LEARNER',
      });
      component.toggleUserMenu();
      fixture.detectChanges();

      expect(component.isAdmin()).toBe(false);
      expect(component.homeRoute()).toBe('/dashboard');

      const el = fixture.nativeElement as HTMLElement;
      const homeLogoLink = el.querySelector<HTMLAnchorElement>('a[aria-label="FocusFlow Home"]');
      expect(homeLogoLink?.getAttribute('href')).toBe('/dashboard');
      expect(el.querySelector('[data-testid="user-menu-admin-portal-link"]')).toBeNull();

      component.toggleMobileMenu();
      fixture.detectChanges();
      expect(el.querySelector('[data-testid="mobile-menu-admin-portal-link"]')).toBeNull();
    });
  });
});
