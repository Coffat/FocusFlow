import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient, HttpContext, HttpParams } from '@angular/common/http';
import { Observable, tap } from 'rxjs';
import { API_ENDPOINTS } from '../constants/api-endpoints';
import { normalizeApiError } from '../api/error-messages';
import { SKIP_GLOBAL_ERROR_TOAST } from '../interceptors/error.interceptor';
import { AppPopupService } from './app-popup.service';
import type { components } from '../api/schema';

export type NotificationItemDTO = components['schemas']['NotificationItemDTO'];
export type NotificationListResponseDTO = components['schemas']['NotificationListResponseDTO'];
export type MarkAllNotificationsReadResponseDTO =
  components['schemas']['MarkAllNotificationsReadResponseDTO'];

export interface LoadNotificationsOptions {
  readonly unreadOnly?: boolean;
  readonly append?: boolean;
  readonly silent?: boolean;
}

export interface NotificationTypeMeta {
  readonly icon: string;
  readonly label: string;
  readonly tone: 'primary' | 'warning' | 'neutral';
}

const DEFAULT_NOTIFICATION_ERROR = 'Không thể tải thông báo. Vui lòng thử lại.';

export function getNotificationTypeMeta(notificationType: string): NotificationTypeMeta {
  switch ((notificationType ?? '').trim().toUpperCase()) {
    case 'OVERDUE_TASK':
      return { icon: 'alert-triangle', label: 'Quá hạn', tone: 'warning' };
    case 'SCHEDULE_APPLIED':
      return { icon: 'calendar-check', label: 'Lịch học', tone: 'primary' };
    case 'SESSION_COMPLETED':
      return { icon: 'check-circle-2', label: 'Phiên học', tone: 'primary' };
    case 'CALENDAR_REVOKED':
      return { icon: 'alert-triangle', label: 'Lịch ngoài', tone: 'warning' };
    case 'BILLING_UPGRADED':
      return { icon: 'crown', label: 'Premium', tone: 'warning' };
    case 'BILLING_DOWNGRADED':
      return { icon: 'info', label: 'Gói dịch vụ', tone: 'neutral' };
    default:
      return { icon: 'bell', label: 'Hệ thống', tone: 'neutral' };
  }
}

export function formatRelativeNotificationTime(
  isoDate: string,
  nowMs: number = Date.now(),
): string {
  const timestamp = Date.parse(isoDate);
  if (Number.isNaN(timestamp)) {
    return '';
  }

  const diffMs = nowMs - timestamp;
  if (diffMs < 60_000) {
    return 'Vừa xong';
  }

  const diffMinutes = Math.floor(diffMs / 60_000);
  if (diffMinutes < 60) {
    return `${diffMinutes} phút trước`;
  }

  const diffHours = Math.floor(diffMs / 3_600_000);
  if (diffHours < 24) {
    return `${diffHours} giờ trước`;
  }

  const diffDays = Math.floor(diffMs / 86_400_000);
  if (diffDays < 7) {
    return `${diffDays} ngày trước`;
  }

  const date = new Date(timestamp);
  const pad = (n: number): string => String(n).padStart(2, '0');
  return `${pad(date.getDate())}/${pad(date.getMonth() + 1)} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

@Injectable({
  providedIn: 'root',
})
export class NotificationService {
  private readonly http = inject(HttpClient);
  private readonly appPopup = inject(AppPopupService);

  readonly items = signal<NotificationItemDTO[]>([]);
  readonly unreadCount = signal<number>(0);
  readonly loading = signal<boolean>(false);
  readonly error = signal<string | null>(null);
  readonly errorCorrelationId = signal<string | null>(null);

  private readonly _total = signal<number>(0);
  readonly total = this._total.asReadonly();

  private readonly _loadingMore = signal<boolean>(false);
  readonly loadingMore = this._loadingMore.asReadonly();

  readonly hasMore = computed<boolean>(() => this.items().length < this._total());

  loadNotifications(limit = 20, offset = 0, options?: LoadNotificationsOptions): void {
    const isAppend = options?.append === true;
    if (isAppend) {
      this._loadingMore.set(true);
    } else {
      this.loading.set(true);
    }
    this.error.set(null);
    this.errorCorrelationId.set(null);

    let params = new HttpParams().set('limit', String(limit)).set('offset', String(offset));
    if (options?.unreadOnly === true) {
      params = params.set('unread_only', 'true');
    }

    const context = new HttpContext().set(SKIP_GLOBAL_ERROR_TOAST, options?.silent ?? true);

    this.http
      .get<NotificationListResponseDTO>(API_ENDPOINTS.NOTIFICATIONS.LIST, {
        params,
        withCredentials: true,
        context,
      })
      .subscribe({
        next: (res) => {
          const incoming = res.items ?? [];
          if (isAppend) {
            this.items.update((existing) => {
              const existingIds = new Set(existing.map((item) => item.id));
              const uniqueIncoming = incoming.filter((item) => !existingIds.has(item.id));
              return [...existing, ...uniqueIncoming];
            });
            this._loadingMore.set(false);
          } else {
            this.items.set(incoming);
            this.loading.set(false);
            const firstUnreadDowngrade = incoming.find(
              (item) =>
                !item.is_read &&
                (item.notification_type ?? '').trim().toUpperCase() === 'BILLING_DOWNGRADED',
            );
            if (firstUnreadDowngrade) {
              this.appPopup.showBillingDowngradedOnceDaily(firstUnreadDowngrade);
            }
          }
          this._total.set(res.total ?? incoming.length);
          this.unreadCount.set(res.unread_count ?? 0);
        },
        error: (err: unknown) => {
          const normalized = normalizeApiError(err, DEFAULT_NOTIFICATION_ERROR);
          const resolvedMessage =
            normalized.status >= 500 && !normalized.code && !normalized.isTimeout
              ? DEFAULT_NOTIFICATION_ERROR
              : normalized.message;
          this.error.set(resolvedMessage);
          this.errorCorrelationId.set(normalized.correlationId);
          if (isAppend) {
            this._loadingMore.set(false);
          } else {
            this.loading.set(false);
          }
        },
      });
  }

  markRead(id: string): Observable<NotificationItemDTO> {
    return this.http
      .post<NotificationItemDTO>(
        API_ENDPOINTS.NOTIFICATIONS.MARK_READ(id),
        {},
        { withCredentials: true },
      )
      .pipe(
        tap((updated) => {
          let decremented = false;
          this.items.update((list) =>
            list.map((item) => {
              if (item.id === id) {
                if (!item.is_read && updated.is_read) {
                  decremented = true;
                }
                return updated;
              }
              return item;
            }),
          );
          if (decremented) {
            this.unreadCount.update((c) => Math.max(0, c - 1));
          }
        }),
      );
  }

  markAllRead(): Observable<MarkAllNotificationsReadResponseDTO> {
    return this.http
      .post<MarkAllNotificationsReadResponseDTO>(
        API_ENDPOINTS.NOTIFICATIONS.READ_ALL,
        {},
        { withCredentials: true },
      )
      .pipe(
        tap(() => {
          const nowIso = new Date().toISOString();
          this.items.update((list) =>
            list.map((item) =>
              item.is_read ? item : { ...item, is_read: true, read_at: item.read_at ?? nowIso },
            ),
          );
          this.unreadCount.set(0);
        }),
      );
  }
}
