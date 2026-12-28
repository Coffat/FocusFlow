import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { firstValueFrom } from 'rxjs';
import {
  NotificationService,
  formatRelativeNotificationTime,
  getNotificationTypeMeta,
  type NotificationItemDTO,
} from './notification.service';
import { SKIP_GLOBAL_ERROR_TOAST } from '../interceptors/error.interceptor';
import { AppPopupService } from './app-popup.service';

describe('NotificationService (FE-MOCK-08)', () => {
  let service: NotificationService;
  let httpMock: HttpTestingController;
  let mockAppPopup: {
    showBillingDowngradedOnceDaily: ReturnType<typeof vi.fn>;
  };

  const sampleUnread: NotificationItemDTO = {
    id: 'notif-1',
    notification_type: 'SCHEDULE_APPLIED',
    title: 'Lịch học chính thức đã được áp dụng',
    content: 'Lộ trình Học TypeScript đã có lịch học mới.',
    resource_url: '/schedule',
    is_read: false,
    read_at: null,
    created_at: '2026-11-21T09:00:00Z',
  };

  const sampleRead: NotificationItemDTO = {
    id: 'notif-2',
    notification_type: 'SYSTEM_INFO',
    title: 'Chào mừng đến FocusFlow',
    content: 'Bắt đầu thiết lập thời gian rảnh.',
    resource_url: '/availability',
    is_read: true,
    read_at: '2026-11-20T09:00:00Z',
    created_at: '2026-11-20T08:00:00Z',
  };

  const sampleThird: NotificationItemDTO = {
    id: 'notif-3',
    notification_type: 'OVERDUE_TASK',
    title: 'Nhiệm vụ đã quá hạn',
    content: 'Ôn tập RxJS đã quá hạn 1 ngày.',
    resource_url: '/tasks',
    is_read: false,
    read_at: null,
    created_at: '2026-11-19T08:00:00Z',
  };

  beforeEach(() => {
    mockAppPopup = {
      showBillingDowngradedOnceDaily: vi.fn().mockReturnValue(true),
    };

    TestBed.configureTestingModule({
      providers: [
        NotificationService,
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AppPopupService, useValue: mockAppPopup },
      ],
    });
    service = TestBed.inject(NotificationService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('loadNotifications gọi GET /api/v1/account/notifications với withCredentials và cập nhật items + total + unreadCount', () => {
    service.loadNotifications(10, 0);
    expect(service.loading()).toBe(true);

    const req = httpMock.expectOne('/api/v1/account/notifications?limit=10&offset=0');
    expect(req.request.method).toBe('GET');
    expect(req.request.withCredentials).toBe(true);
    expect(req.request.context.get(SKIP_GLOBAL_ERROR_TOAST)).toBe(true);
    req.flush({
      items: [sampleUnread, sampleRead],
      total: 5,
      unread_count: 1,
    });

    expect(service.loading()).toBe(false);
    expect(service.error()).toBeNull();
    expect(service.items().length).toBe(2);
    expect(service.total()).toBe(5);
    expect(service.hasMore()).toBe(true);
    expect(service.unreadCount()).toBe(1);
  });

  it('loadNotifications hỗ trợ unreadOnly=true và append=true không trùng lặp id', () => {
    service.loadNotifications(20, 0, { unreadOnly: true });
    const req1 = httpMock.expectOne(
      '/api/v1/account/notifications?limit=20&offset=0&unread_only=true',
    );
    req1.flush({
      items: [sampleUnread],
      total: 2,
      unread_count: 2,
    });

    expect(service.items().map((i) => i.id)).toEqual(['notif-1']);
    expect(service.hasMore()).toBe(true);

    service.loadNotifications(20, 1, { unreadOnly: true, append: true });
    expect(service.loadingMore()).toBe(true);
    expect(service.loading()).toBe(false);

    const req2 = httpMock.expectOne(
      '/api/v1/account/notifications?limit=20&offset=1&unread_only=true',
    );
    req2.flush({
      items: [sampleUnread, sampleThird],
      total: 2,
      unread_count: 2,
    });

    expect(service.loadingMore()).toBe(false);
    expect(service.items().map((i) => i.id)).toEqual(['notif-1', 'notif-3']);
    expect(service.hasMore()).toBe(false);
  });

  it('loadNotifications đặt error và KHÔNG sinh thông báo giả khi backend trả lỗi', () => {
    service.loadNotifications();
    const req = httpMock.expectOne('/api/v1/account/notifications?limit=20&offset=0');
    req.flush('Server Error', {
      status: 500,
      statusText: 'Internal Server Error',
      headers: { 'X-Correlation-ID': 'corr-notif-500' },
    });

    expect(service.loading()).toBe(false);
    expect(service.items()).toEqual([]);
    expect(service.unreadCount()).toBe(0);
    expect(service.error()).toBe('Không thể tải thông báo. Vui lòng thử lại.');
    expect(service.errorCorrelationId()).toBe('corr-notif-500');
  });

  it('markRead gọi POST /api/v1/account/notifications/{id}/read và giảm unreadCount trên HTTP 200', async () => {
    service.items.set([sampleUnread, sampleRead]);
    service.unreadCount.set(1);

    const promise = firstValueFrom(service.markRead('notif-1'));
    const req = httpMock.expectOne('/api/v1/account/notifications/notif-1/read');
    expect(req.request.method).toBe('POST');
    expect(req.request.withCredentials).toBe(true);
    req.flush({
      ...sampleUnread,
      is_read: true,
      read_at: '2026-11-21T09:10:00Z',
    });

    const updated = await promise;
    expect(updated.is_read).toBe(true);
    expect(service.unreadCount()).toBe(0);
    expect(service.items()[0].is_read).toBe(true);
  });

  it('markAllRead gọi POST /api/v1/account/notifications/read-all và đặt tất cả đã đọc + unreadCount = 0', async () => {
    service.items.set([sampleUnread, sampleRead]);
    service.unreadCount.set(1);

    const promise = firstValueFrom(service.markAllRead());
    const req = httpMock.expectOne('/api/v1/account/notifications/read-all');
    expect(req.request.method).toBe('POST');
    expect(req.request.withCredentials).toBe(true);
    req.flush({ updated_count: 1 });

    const res = await promise;
    expect(res.updated_count).toBe(1);
    expect(service.unreadCount()).toBe(0);
    expect(service.items().every((i) => i.is_read)).toBe(true);
  });

  describe('Pure helpers: getNotificationTypeMeta & formatRelativeNotificationTime', () => {
    it('ánh xạ đúng metadata cho từng loại thông báo và fallback mặc định', () => {
      expect(getNotificationTypeMeta('OVERDUE_TASK')).toEqual({
        icon: 'alert-triangle',
        label: 'Quá hạn',
        tone: 'warning',
      });
      expect(getNotificationTypeMeta('SCHEDULE_APPLIED')).toEqual({
        icon: 'calendar-check',
        label: 'Lịch học',
        tone: 'primary',
      });
      expect(getNotificationTypeMeta('SESSION_COMPLETED')).toEqual({
        icon: 'check-circle-2',
        label: 'Phiên học',
        tone: 'primary',
      });
      expect(getNotificationTypeMeta('CALENDAR_REVOKED').label).toBe('Lịch ngoài');
      expect(getNotificationTypeMeta('BILLING_UPGRADED')).toEqual({
        icon: 'crown',
        label: 'Premium',
        tone: 'warning',
      });
      expect(getNotificationTypeMeta('BILLING_DOWNGRADED')).toEqual({
        icon: 'info',
        label: 'Gói dịch vụ',
        tone: 'neutral',
      });
      expect(getNotificationTypeMeta('UNKNOWN_TYPE')).toEqual({
        icon: 'bell',
        label: 'Hệ thống',
        tone: 'neutral',
      });
    });

    it('định dạng đúng thời gian tương đối tiếng Việt và fallback dd/MM HH:mm', () => {
      const now = Date.parse('2026-11-28T10:00:00Z');
      expect(formatRelativeNotificationTime('2026-11-28T09:59:30Z', now)).toBe('Vừa xong');
      expect(formatRelativeNotificationTime('2026-11-28T09:55:00Z', now)).toBe('5 phút trước');
      expect(formatRelativeNotificationTime('2026-11-28T08:00:00Z', now)).toBe('2 giờ trước');
      expect(formatRelativeNotificationTime('2026-11-25T10:00:00Z', now)).toBe('3 ngày trước');

      const older = formatRelativeNotificationTime('2026-11-01T08:30:00Z', now);
      expect(older).toMatch(/^\d{2}\/\d{2} \d{2}:\d{2}$/);
      expect(formatRelativeNotificationTime('invalid-date', now)).toBe('');
    });
  });

  it('gọi AppPopupService.showBillingDowngradedOnceDaily khi tải lần đầu có BILLING_DOWNGRADED chưa đọc', () => {
    const unreadDowngrade: NotificationItemDTO = {
      id: 'notif-downgrade-unread',
      notification_type: 'BILLING_DOWNGRADED',
      title: 'Gói Premium đã hết hạn',
      content: 'Tài khoản đã chuyển về gói Miễn phí.',
      resource_url: '/roadmaps',
      is_read: false,
      read_at: null,
      created_at: '2026-11-28T07:00:00Z',
    };

    service.loadNotifications(20, 0);
    const req = httpMock.expectOne('/api/v1/account/notifications?limit=20&offset=0');
    req.flush({
      items: [sampleUnread, unreadDowngrade],
      total: 2,
      unread_count: 2,
    });

    expect(mockAppPopup.showBillingDowngradedOnceDaily).toHaveBeenCalledTimes(1);
    expect(mockAppPopup.showBillingDowngradedOnceDaily).toHaveBeenCalledWith(unreadDowngrade);
  });

  it('không gọi showBillingDowngradedOnceDaily khi append=true hoặc thông báo đã đọc', () => {
    const readDowngrade: NotificationItemDTO = {
      id: 'notif-downgrade-read',
      notification_type: 'BILLING_DOWNGRADED',
      title: 'Gói Premium đã hết hạn',
      content: 'Đã đọc trước đó.',
      resource_url: '/roadmaps',
      is_read: true,
      read_at: '2026-11-27T08:00:00Z',
      created_at: '2026-11-27T07:00:00Z',
    };

    service.loadNotifications(20, 0);
    const req1 = httpMock.expectOne('/api/v1/account/notifications?limit=20&offset=0');
    req1.flush({
      items: [readDowngrade],
      total: 2,
      unread_count: 1,
    });

    service.loadNotifications(20, 1, { append: true });
    const req2 = httpMock.expectOne('/api/v1/account/notifications?limit=20&offset=1');
    req2.flush({
      items: [{ ...readDowngrade, id: 'notif-downgrade-page2', is_read: false }],
      total: 2,
      unread_count: 1,
    });

    expect(mockAppPopup.showBillingDowngradedOnceDaily).not.toHaveBeenCalled();
  });
});
