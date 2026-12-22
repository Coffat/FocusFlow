import { DatePipe, NgClass } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import {
  AlertTriangle,
  Bell,
  CalendarCheck,
  Check,
  CheckCheck,
  CheckCircle2,
  ChevronRight,
  Crown,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import { normalizeApiError } from '../../core/api/error-messages';
import { AppToastService } from '../../core/services/app-toast.service';
import {
  NotificationItemDTO,
  NotificationService,
  NotificationTypeMeta,
  formatRelativeNotificationTime,
  getNotificationTypeMeta,
} from '../../core/services/notification.service';
import { EmptyStateComponent } from '../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '../../shared/ui/page-header/page-header.component';

export type NotificationFilterTab = 'all' | 'unread';
export type NotificationTimeGroupKey = 'today' | 'this_week' | 'earlier';

export interface NotificationTimeGroup {
  readonly key: NotificationTimeGroupKey;
  readonly label: string;
  readonly items: readonly NotificationItemDTO[];
  readonly unreadCount: number;
}

const PAGE_SIZE = 20;
const MS_PER_DAY = 86_400_000;

/** Groups notifications into local calendar-day buckets in fixed display order. */
export function groupNotificationsByTime(
  items: readonly NotificationItemDTO[],
  now: Date = new Date(),
): readonly NotificationTimeGroup[] {
  const startOfTodayMs = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate(),
  ).getTime();
  const startOfWeekMs = startOfTodayMs - 7 * MS_PER_DAY;

  const buckets: Record<NotificationTimeGroupKey, NotificationItemDTO[]> = {
    today: [],
    this_week: [],
    earlier: [],
  };

  for (const item of items) {
    const createdMs = Date.parse(item.created_at);
    if (Number.isNaN(createdMs) || createdMs < startOfWeekMs) {
      buckets.earlier.push(item);
    } else if (createdMs >= startOfTodayMs) {
      buckets.today.push(item);
    } else {
      buckets.this_week.push(item);
    }
  }

  const definitions: ReadonlyArray<{ key: NotificationTimeGroupKey; label: string }> = [
    { key: 'today', label: 'Hôm nay' },
    { key: 'this_week', label: 'Tuần này' },
    { key: 'earlier', label: 'Trước đó' },
  ];

  return definitions
    .filter(({ key }) => buckets[key].length > 0)
    .map(({ key, label }) => ({
      key,
      label,
      items: buckets[key],
      unreadCount: buckets[key].filter((item) => !item.is_read).length,
    }));
}

@Component({
  selector: 'ff-notifications-page',
  standalone: true,
  imports: [DatePipe, NgClass, LucideAngularModule, ErrorStateComponent, EmptyStateComponent, PageHeaderComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Bell,
        CalendarCheck,
        Check,
        CheckCheck,
        CheckCircle2,
        ChevronRight,
        Crown,
        Info,
      }),
    },
  ],
  templateUrl: './notifications-page.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NotificationsPageComponent implements OnInit {
  private readonly notificationService = inject(NotificationService);
  private readonly appToast = inject(AppToastService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly items = this.notificationService.items;
  readonly total = this.notificationService.total;
  readonly unreadCount = this.notificationService.unreadCount;
  readonly loading = this.notificationService.loading;
  readonly loadingMore = this.notificationService.loadingMore;
  readonly hasMore = this.notificationService.hasMore;
  readonly error = this.notificationService.error;
  readonly errorCorrelationId = this.notificationService.errorCorrelationId;

  readonly activeFilter = signal<NotificationFilterTab>('all');
  readonly markingAllRead = signal<boolean>(false);

  readonly displayedItems = computed<readonly NotificationItemDTO[]>(() => {
    const list = this.items();
    return this.activeFilter() === 'unread' ? list.filter((item) => !item.is_read) : list;
  });

  readonly groupedNotifications = computed<readonly NotificationTimeGroup[]>(() =>
    groupNotificationsByTime(this.displayedItems()),
  );

  readonly skeletonPlaceholders = [1, 2, 3, 4];

  ngOnInit(): void {
    this.loadList(false);
  }

  setFilter(filter: NotificationFilterTab): void {
    if (this.activeFilter() === filter && !this.error()) {
      return;
    }
    this.activeFilter.set(filter);
    this.loadList(false);
  }

  onRetry(): void {
    this.loadList(false);
  }

  onLoadMore(): void {
    if (!this.hasMore() || this.loadingMore() || this.loading()) {
      return;
    }
    this.loadList(true);
  }

  onMarkAllRead(): void {
    if (this.unreadCount() === 0 || this.markingAllRead()) {
      return;
    }

    this.markingAllRead.set(true);
    this.notificationService
      .markAllRead()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (res) => {
          this.markingAllRead.set(false);
          const count = res.updated_count ?? 0;
          this.appToast.success(
            'Đã đánh dấu tất cả đã đọc',
            count > 0
              ? `Đã cập nhật ${count} thông báo sang trạng thái đã đọc.`
              : 'Tất cả thông báo của bạn đã ở trạng thái đã đọc.',
          );
        },
        error: (err: unknown) => {
          this.markingAllRead.set(false);
          this.appToast.fromApiError(
            normalizeApiError(err, 'Không thể đánh dấu tất cả thông báo đã đọc.'),
          );
        },
      });
  }

  onMarkSingleRead(item: NotificationItemDTO): void {
    if (item.is_read) {
      return;
    }
    this.notificationService
      .markRead(item.id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        error: (err: unknown) => {
          this.appToast.fromApiError(
            normalizeApiError(err, 'Không thể cập nhật trạng thái đã đọc.'),
          );
        },
      });
  }

  onNotificationClick(item: NotificationItemDTO): void {
    this.onMarkSingleRead(item);

    if (item.resource_url) {
      void this.router.navigateByUrl(item.resource_url);
    }
  }

  getTypeMeta(notificationType: string): NotificationTypeMeta {
    return getNotificationTypeMeta(notificationType);
  }

  formatRelativeTime(isoDate: string): string {
    return formatRelativeNotificationTime(isoDate);
  }

  private loadList(append: boolean): void {
    const unreadOnly = this.activeFilter() === 'unread';
    const offset = append ? this.items().length : 0;
    this.notificationService.loadNotifications(PAGE_SIZE, offset, {
      unreadOnly,
      append,
      silent: true,
    });
  }
}
