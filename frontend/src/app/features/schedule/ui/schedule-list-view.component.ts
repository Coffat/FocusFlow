import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  CalendarOff,
  ChevronRight,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  ShieldCheck,
} from 'lucide-angular';
import {
  ScheduleDayGroup,
  WeeklyScheduleItemResponse,
  formatLocalTime,
} from '../models/schedule.model';

@Component({
  selector: 'ff-schedule-list-view',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        CalendarOff,
        ChevronRight,
        ShieldCheck,
      }),
    },
  ],
  styleUrl: './schedule-list-view.component.css',
  template: `
    <div
      [class]="
        embedded()
          ? 'divide-y divide-[var(--hairline)] bg-[var(--surface-container-lowest)]'
          : 'rounded-xl border border-[var(--outline-variant)] divide-y divide-[var(--hairline)] overflow-hidden bg-[var(--surface-container-lowest)]'
      "
      data-testid="schedule-list-view"
    >
      @for (group of dayGroups(); track group.localDate) {
        <section>
          @if (showDayHeading()) {
            <header class="agenda-day-heading" [class.agenda-day-heading-today]="group.isToday">
              <h2>{{ group.isToday ? 'Hôm nay · ' : '' }}{{ group.dayLabel }}</h2>
              @if (group.capacityMinutes; as capacity) {
                <span class="ff-tabular text-[11.5px]" [class.text-[var(--warning)]]="group.scheduledMinutes > capacity">
                  {{ group.scheduledMinutes }}/{{ capacity }} phút
                </span>
              }
            </header>
          }

          <!-- External Busy Blocks for Day -->
          @if (group.busyBlocks.length > 0) {
            <div class="px-4 py-2 border-b border-[var(--hairline-subtle)] bg-[var(--surface)]/50 space-y-1.5">
              @for (busy of group.busyBlocks; track busy.start_at + $index) {
                <div
                  class="agenda-busy-row px-3 py-1.5 rounded-md flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--on-surface-variant)]"
                >
                  <div class="flex items-center gap-1.5 min-w-0">
                    <lucide-icon name="calendar-off" [size]="12" class="shrink-0 opacity-70" aria-hidden="true"></lucide-icon>
                    <span class="font-medium truncate">{{ busy.summary || 'Bận' }}</span>
                    <span class="text-[11px] opacity-70">&middot; Google Calendar</span>
                  </div>
                  <span class="ff-tabular text-[11px] shrink-0">
                    {{ formatRange(busy.start_at, busy.end_at) }}
                  </span>
                </div>
              }
            </div>
          }

          @for (item of group.items; track item.block_id) {
            <article class="agenda-session" data-testid="schedule-block-item"
              [class.agenda-selected]="selectedBlockId() === item.block_id">
              <div class="agenda-time">
                <span class="agenda-marker" [style.background]="getStatusDotColor(item)" aria-hidden="true"></span>
                <span>{{ formatRange(item.start_time, item.end_time) }}</span>
              </div>

              <div class="agenda-description">
                <button type="button" class="agenda-title" [class.agenda-title-completed]="isCompleted(item)" (click)="selectBlock.emit(item)">
                  <span>{{ item.task?.title ?? item.roadmap_title }}</span>
                  <lucide-icon name="chevron-right" [size]="14" aria-hidden="true" />
                </button>
                <div class="agenda-meta">
                  @if (item.task?.title) {
                    <span>{{ item.roadmap_title }}</span>
                    <span class="agenda-meta-sep" aria-hidden="true">&middot;</span>
                  }
                  <span class="ff-tabular">{{ item.scheduled_duration_minutes }} phút</span>
                  @if (getInlineStatusText(item); as status) {
                    <span class="agenda-meta-sep" aria-hidden="true">&middot;</span>
                    <span class="font-medium" [style.color]="status.color">{{ status.label }}</span>
                  }
                  @if (item.is_protected) {
                    <span class="agenda-meta-sep" aria-hidden="true">&middot;</span>
                    <span class="inline-flex items-center gap-1 text-[var(--primary)]">
                      <lucide-icon name="shield-check" [size]="12" aria-hidden="true" />
                      Bảo vệ
                    </span>
                  }
                </div>
              </div>

              @if (canStudy(item)) {
                <div class="agenda-actions">
                  <a [routerLink]="['/workspace']" [queryParams]="{ taskId: item.task_id }"
                    class="agenda-study">Vào học</a>
                  <button type="button" class="agenda-short" [disabled]="submitting()"
                    (click)="startMvs.emit(item)">Học 15 phút</button>
                </div>
              }
            </article>
          }
        </section>
      }
    </div>
  `,
})
export class ScheduleListViewComponent {
  readonly embedded = input<boolean>(false);
  readonly showDayHeading = input(true);
  readonly dayGroups = input<ScheduleDayGroup[]>([]);
  readonly selectedBlockId = input<string | null>(null);
  readonly submitting = input<boolean>(false);

  readonly selectBlock = output<WeeklyScheduleItemResponse>();
  readonly startMvs = output<WeeklyScheduleItemResponse>();

  formatRange(startIso: string, endIso: string): string {
    return `${formatLocalTime(startIso)}–${formatLocalTime(endIso)}`;
  }

  getStatusDotColor(item: WeeklyScheduleItemResponse): string {
    if (this.isCompleted(item)) return 'color-mix(in srgb, var(--primary) 45%, transparent)';
    if (item.task?.is_overdue) return 'var(--error)';
    if (item.block_type?.toUpperCase() === 'MVS') return 'var(--warning)';
    if (item.task?.is_blocked) return 'var(--warning)';
    if (this.isStalled(item)) return 'var(--sched-slate, #475569)';
    if (item.block_status === 'CANCELLED') return 'var(--outline)';
    return 'var(--primary)';
  }

  getInlineStatusText(
    item: WeeklyScheduleItemResponse
  ): { label: string; color: string } | null {
    if (this.isCompleted(item)) {
      return { label: 'Hoàn thành', color: 'var(--primary)' };
    }
    if (item.block_status === 'CANCELLED') {
      return { label: 'Đã hủy', color: 'var(--on-surface-variant)' };
    }
    if (item.task?.is_overdue) {
      return { label: 'Quá hạn', color: 'var(--error)' };
    }
    if (item.task?.is_blocked) {
      return { label: 'Bị chặn', color: 'var(--warning)' };
    }
    if (this.isStalled(item)) {
      return {
        label: `Đình trệ (${item.task?.reschedule_count ?? 3} lần)`,
        color: 'var(--sched-slate, #475569)',
      };
    }
    if (item.block_type?.toUpperCase() === 'MVS') {
      return { label: 'Học 15 phút', color: 'var(--sched-amber, var(--warning))' };
    }
    return null;
  }

  isCompleted(item: WeeklyScheduleItemResponse): boolean {
    return item.block_status === 'COMPLETED' || item.task?.status === 'COMPLETED';
  }

  isStalled(item: WeeklyScheduleItemResponse): boolean {
    return Boolean(item.task?.is_stalled || (item.task?.reschedule_count ?? 0) >= 3);
  }

  canStudy(item: WeeklyScheduleItemResponse): boolean {
    return (
      Boolean(item.task_id) &&
      !this.isCompleted(item) &&
      item.block_status !== 'CANCELLED'
    );
  }
}
