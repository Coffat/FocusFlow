import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { computed, signal } from '@angular/core';
import { of, throwError } from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';
import { NotificationsPageComponent } from './notifications-page.component';
import {
  NotificationService,
  type NotificationItemDTO,
} from '../../core/services/notification.service';
import { AppToastService } from '../../core/services/app-toast.service';

describe('NotificationsPageComponent', () => {
  let fixture: ComponentFixture<NotificationsPageComponent>;
  let router: Router;
  let mockItems: ReturnType<typeof signal<NotificationItemDTO[]>>;
  let mockTotal: ReturnType<typeof signal<number>>;
  let mockUnreadCount: ReturnType<typeof signal<number>>;
  let mockLoading: ReturnType<typeof signal<boolean>>;
  let mockLoadingMore: ReturnType<typeof signal<boolean>>;
  let mockError: ReturnType<typeof signal<string | null>>;
  let mockErrorCorrelationId: ReturnType<typeof signal<string | null>>;

  let mockNotificationService: {
    items: ReturnType<typeof signal<NotificationItemDTO[]>>;
    total: ReturnType<typeof signal<number>>;
    unreadCount: ReturnType<typeof signal<number>>;
    loading: ReturnType<typeof signal<boolean>>;
    loadingMore: ReturnType<typeof signal<boolean>>;
    hasMore: ReturnType<typeof computed<boolean>>;
    error: ReturnType<typeof signal<string | null>>;
    errorCorrelationId: ReturnType<typeof signal<string | null>>;
    loadNotifications: ReturnType<typeof vi.fn>;
    markRead: ReturnType<typeof vi.fn>;
    markAllRead: ReturnType<typeof vi.fn>;
  };

  let mockAppToast: {
    success: ReturnType<typeof vi.fn>;
    fromApiError: ReturnType<typeof vi.fn>;
  };

  const unreadItem: NotificationItemDTO = {
    id: 'n-1',
    notification_type: 'OVERDUE_TASK',
    title: 'Nhiệm vụ quá hạn',
    content: 'Ôn tập Signals đã quá hạn.',
    resource_url: '/tasks',
    is_read: false,
    read_at: null,
    created_at: new Date().toISOString(),
  };

  const readItem: NotificationItemDTO = {
    id: 'n-2',
    notification_type: 'SCHEDULE_APPLIED',
    title: 'Lịch học mới đã áp dụng',
    content: 'Tuần này có 5 buổi học.',
    resource_url: '/schedule',
    is_read: true,
    read_at: new Date().toISOString(),
    created_at: new Date().toISOString(),
  };

  beforeEach(async () => {
    mockItems = signal<NotificationItemDTO[]>([]);
    mockTotal = signal<number>(0);
    mockUnreadCount = signal<number>(0);
    mockLoading = signal<boolean>(false);
    mockLoadingMore = signal<boolean>(false);
    mockError = signal<string | null>(null);
    mockErrorCorrelationId = signal<string | null>(null);

    mockNotificationService = {
      items: mockItems,
      total: mockTotal,
      unreadCount: mockUnreadCount,
      loading: mockLoading,
      loadingMore: mockLoadingMore,
      hasMore: computed(() => mockItems().length < mockTotal()),
      error: mockError,
      errorCorrelationId: mockErrorCorrelationId,
      loadNotifications: vi.fn(),
      markRead: vi.fn().mockReturnValue(of({ ...unreadItem, is_read: true })),
      markAllRead: vi.fn().mockReturnValue(of({ updated_count: 1 })),
    };

    mockAppToast = {
      success: vi.fn(),
      fromApiError: vi.fn(),
    };

    await TestBed.configureTestingModule({
      imports: [NotificationsPageComponent],
      providers: [
        provideRouter([]),
        { provide: NotificationService, useValue: mockNotificationService },
        { provide: AppToastService, useValue: mockAppToast },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(NotificationsPageComponent);
    router = TestBed.inject(Router);
    vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    fixture.detectChanges();
  });

  it('tự động tải danh sách thông báo khi khởi tạo', () => {
    expect(mockNotificationService.loadNotifications).toHaveBeenCalledWith(20, 0, {
      unreadOnly: false,
      append: false,
      silent: true,
    });
  });

  it('chuyển tab lọc Chưa đọc / Tất cả gọi đúng unreadOnly', () => {
    mockNotificationService.loadNotifications.mockClear();
    const el = fixture.nativeElement as HTMLElement;

    const unreadTab = el.querySelector<HTMLButtonElement>(
      '[data-testid="notifications-filter-unread"]',
    );
    unreadTab?.click();
    fixture.detectChanges();

    expect(mockNotificationService.loadNotifications).toHaveBeenCalledWith(20, 0, {
      unreadOnly: true,
      append: false,
      silent: true,
    });

    const allTab = el.querySelector<HTMLButtonElement>('[data-testid="notifications-filter-all"]');
    allTab?.click();
    fixture.detectChanges();

    expect(mockNotificationService.loadNotifications).toHaveBeenLastCalledWith(20, 0, {
      unreadOnly: false,
      append: false,
      silent: true,
    });
  });

  it('hiển thị skeleton khi đang tải và ff-error-state có nút Thử lại khi lỗi', () => {
    mockLoading.set(true);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="notifications-loading"]')).toBeTruthy();

    mockLoading.set(false);
    mockError.set('Không thể tải thông báo. Vui lòng thử lại.');
    mockErrorCorrelationId.set('corr-err-99');
    fixture.detectChanges();

    expect(el.querySelector('[data-testid="notifications-error-state"]')).toBeTruthy();
    expect(el.textContent).toContain('corr-err-99');

    mockNotificationService.loadNotifications.mockClear();
    el.querySelector<HTMLButtonElement>('[data-testid="ff-error-retry-btn"]')?.click();
    expect(mockNotificationService.loadNotifications).toHaveBeenCalledTimes(1);
  });

  it('hiển thị trạng thái rỗng phù hợp cho tab Tất cả và tab Chưa đọc', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="notifications-empty-state"]')?.textContent).toContain(
      'Chưa có thông báo nào',
    );

    el.querySelector<HTMLButtonElement>('[data-testid="notifications-filter-unread"]')?.click();
    fixture.detectChanges();
    expect(el.querySelector('[data-testid="notifications-empty-state"]')?.textContent).toContain(
      'Bạn đã đọc hết thông báo',
    );
  });

  it('hiển thị thẻ thông báo theo nhóm thời gian, hỗ trợ click/bàn phím và nút Đánh dấu đã đọc tại chỗ', () => {
    const now = new Date();
    const twoDaysAgo = new Date(now.getTime() - 2 * 86_400_000).toISOString();
    const tenDaysAgo = new Date(now.getTime() - 10 * 86_400_000).toISOString();

    const weekItem: NotificationItemDTO = {
      ...readItem,
      id: 'n-week',
      title: 'Phiên học tuần này',
      created_at: twoDaysAgo,
    };
    const earlierItem: NotificationItemDTO = {
      ...readItem,
      id: 'n-old',
      title: 'Cập nhật trước đó',
      created_at: tenDaysAgo,
    };

    mockItems.set([unreadItem, weekItem, earlierItem]);
    mockTotal.set(4);
    mockUnreadCount.set(1);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="notifications-group-today"]')?.textContent).toContain(
      'Hôm nay',
    );
    expect(
      el.querySelector('[data-testid="notifications-group-this_week"]')?.textContent,
    ).toContain('Tuần này');
    expect(el.querySelector('[data-testid="notifications-group-earlier"]')?.textContent).toContain(
      'Trước đó',
    );

    const cards = el.querySelectorAll<HTMLElement>('[data-testid="notifications-page-item"]');
    expect(cards.length).toBe(3);
    expect(cards[0].textContent).toContain('Quá hạn');
    expect(cards[0].textContent).toContain('Nhiệm vụ quá hạn');
    expect(el.querySelectorAll('[data-testid="notifications-item-unread-dot"]').length).toBe(1);

    // Quick-triage "Đánh dấu đã đọc" button must mark read WITHOUT navigating
    const quickMarkBtn = cards[0].querySelector<HTMLButtonElement>(
      '[data-testid="notifications-item-mark-read-btn"]',
    );
    expect(quickMarkBtn).toBeTruthy();
    quickMarkBtn?.click();
    expect(mockNotificationService.markRead).toHaveBeenCalledTimes(1);
    expect(mockNotificationService.markRead).toHaveBeenCalledWith('n-1');
    expect(router.navigateByUrl).not.toHaveBeenCalled();

    // Clicking the row itself marks read and navigates to resource_url
    mockNotificationService.markRead.mockClear();
    cards[0].click();
    expect(mockNotificationService.markRead).toHaveBeenCalledWith('n-1');
    expect(router.navigateByUrl).toHaveBeenCalledWith('/tasks');

    // Keyboard activation (Enter / Space) on row triggers navigation
    (router.navigateByUrl as ReturnType<typeof vi.fn>).mockClear();
    cards[1].dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    expect(router.navigateByUrl).toHaveBeenCalledWith('/schedule');

    (router.navigateByUrl as ReturnType<typeof vi.fn>).mockClear();
    cards[1].dispatchEvent(new KeyboardEvent('keydown', { key: ' ', bubbles: true }));
    expect(router.navigateByUrl).toHaveBeenCalledWith('/schedule');

    // Load more button visible when items.length < total
    mockNotificationService.loadNotifications.mockClear();
    const loadMoreBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="notifications-load-more-btn"]',
    );
    expect(loadMoreBtn).toBeTruthy();
    loadMoreBtn?.click();
    expect(mockNotificationService.loadNotifications).toHaveBeenCalledWith(20, 3, {
      unreadOnly: false,
      append: true,
      silent: true,
    });
  });

  it('nhấn Đánh dấu tất cả đã đọc gọi markAllRead và hiện toast thành công hoặc báo lỗi', () => {
    mockItems.set([unreadItem]);
    mockTotal.set(1);
    mockUnreadCount.set(1);
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    const markAllBtn = el.querySelector<HTMLButtonElement>(
      '[data-testid="notifications-mark-all-btn"]',
    );
    markAllBtn?.click();

    expect(mockNotificationService.markAllRead).toHaveBeenCalledTimes(1);
    expect(mockAppToast.success).toHaveBeenCalledWith(
      'Đã đánh dấu tất cả đã đọc',
      expect.stringContaining('1 thông báo'),
    );

    mockNotificationService.markAllRead.mockReturnValueOnce(
      throwError(() => new HttpErrorResponse({ status: 500, statusText: 'Error' })),
    );
    markAllBtn?.click();
    expect(mockAppToast.fromApiError).toHaveBeenCalledTimes(1);
  });
});
