import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  CalendarOff,
  CheckCircle2,
  ChevronRight,
  Clock,
  Lock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  Play,
  ShieldCheck,
  Zap,
} from 'lucide-angular';
import {
  ScheduleDayGroup,
  WeeklyScheduleItemResponse,
  formatLocalTimeRange,
  getRoadmapAccent,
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
        AlertTriangle,
        CalendarOff,
        CheckCircle2,
        ChevronRight,
        Clock,
        Lock,
        PauseCircle,
        Play,
        ShieldCheck,
        Zap,
      }),
    },
  ],
  styles: [':host { display: block; width: 100%; }'],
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
          <!-- Day Header -->
          <header
            class="px-4 py-2.5 border-b border-[var(--hairline-subtle)] flex flex-wrap items-center justify-between gap-2"
            [class]="
              group.isToday
                ? 'bg-[var(--primary)]/[0.04]'
                : 'bg-[var(--surface-container-low)]/55'
            "
          >
            <div class="flex items-center gap-2 min-w-0">
              @if (group.isToday) {
                <span class="w-1.5 h-1.5 rounded-full bg-[var(--primary)] shrink-0" aria-hidden="true"></span>
              }
              <h2
                class="font-sans text-[13px] font-semibold truncate"
                [style.color]="group.isToday ? 'var(--primary)' : 'var(--on-surface)'"
              >
                {{ group.dayLabel }}
              </h2>
              @if (group.isToday) {
                <span class="text-[11px] font-medium text-[var(--primary)]">
                  &middot; Hôm nay
                </span>
              }
            </div>

            <div class="flex items-center gap-3 text-xs ff-tabular text-[var(--on-surface-variant)]">
              <span>{{ group.items.length }} buổi</span>
              @if (group.capacityMinutes !== null && group.capacityMinutes > 0) {
                <span
                  [style.color]="
                    group.scheduledMinutes > group.capacityMinutes
                      ? 'var(--warning)'
                      : 'var(--on-surface-variant)'
                  "
                >
                  {{ group.scheduledMinutes }}/{{ group.capacityMinutes }} phút
                </span>
              }
            </div>
          </header>

          <!-- External Busy Blocks for Day -->
          @if (group.busyBlocks.length > 0) {
            <div class="px-4 py-2 border-b border-[var(--hairline-subtle)] bg-[var(--surface-container-low)]/30 space-y-1.5">
              @for (busy of group.busyBlocks; track busy.start_at + $index) {
                <div
                  class="ff-hatched-busy !border !border-[var(--hairline)] px-3 py-1.5 rounded-md flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--on-surface-variant)]"
                >
                  <div class="flex items-center gap-1.5 min-w-0">
                    <lucide-icon name="calendar-off" [size]="12" class="shrink-0 opacity-75" aria-hidden="true"></lucide-icon>
                    <span class="font-medium truncate">{{ busy.summary || 'Bận' }}</span>
                    <span class="text-[11px] opacity-75">&middot; Google Calendar</span>
                  </div>
                  <span class="ff-tabular text-[11px] shrink-0">
                    {{ formatRange(busy.start_at, busy.end_at) }}
                  </span>
                </div>
              }
            </div>
          }

          <!-- Study Blocks -->
          <div class="divide-y divide-[var(--hairline-subtle)]">
            @for (item of group.items; track item.block_id) {
              <article
                data-testid="schedule-block-item"
                class="px-4 py-3 flex flex-col md:flex-row md:items-center justify-between gap-3 transition-colors hover:bg-[var(--surface-container-low)]/40"
                [class.bg-[var(--surface-container-low)]]="selectedBlockId() === item.block_id"
              >
                <div class="flex items-start md:items-center gap-3 min-w-0 flex-1">
                  <!-- Status Dot -->
                  <span
                    class="w-2 h-2 rounded-full shrink-0 mt-1.5 md:mt-0"
                    [style.background-color]="getStatusDotColor(item)"
                    aria-hidden="true"
                  ></span>

                  <!-- Geist Mono Time Slot -->
                  <span
                    class="ff-tabular text-xs font-medium text-[var(--on-surface-variant)] w-[98px] shrink-0"
                  >
                    {{ formatRange(item.start_time, item.end_time) }}
                  </span>

                  <!-- Title + Quiet Inline Status & Metadata (no pill stacks) -->
                  <div class="min-w-0 flex-1 space-y-0.5">
                    <div class="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                      <button
                        type="button"
                        (click)="selectBlock.emit(item)"
                        class="font-sans text-[13.5px] font-medium text-[var(--on-surface)] hover:text-[var(--primary)] text-left transition-colors cursor-pointer bg-transparent border-0 p-0"
                        [class.line-through]="isCompleted(item)"
                        [class.opacity-70]="isCompleted(item)"
                      >
                        {{ item.task?.title ?? item.roadmap_title }}
                      </button>

                      @if (getInlineStatusText(item); as status) {
                        <span
                          class="text-xs font-medium shrink-0"
                          [style.color]="status.color"
                        >
                          &middot; {{ status.label }}
                        </span>
                      }
                      @if (item.is_protected) {
                        <span class="inline-flex items-center gap-1 text-[11px] text-[var(--primary)] shrink-0">
                          <lucide-icon name="shield-check" [size]="11" aria-hidden="true"></lucide-icon>
                          <span>Bảo vệ</span>
                        </span>
                      }
                    </div>

                    <div class="text-xs text-[var(--on-surface-variant)] flex flex-wrap items-center gap-x-2 gap-y-0.5">
                      <span>{{ item.roadmap_title }}</span>
                      <span aria-hidden="true">&middot;</span>
                      <span class="ff-tabular">{{ item.scheduled_duration_minutes }} phút</span>
                      @if (item.placement_rationale) {
                        <span aria-hidden="true">&middot;</span>
                        <span class="truncate max-w-md opacity-85">{{ item.placement_rationale }}</span>
                      }
                    </div>
                  </div>
                </div>

                <!-- Quick Action Buttons -->
                <div class="flex flex-wrap items-center gap-1.5 shrink-0 pl-5 md:pl-0">
                  @if (canStudy(item)) {
                    <a
                      [routerLink]="['/workspace']"
                      [queryParams]="{ taskId: item.task_id }"
                      class="btn-pill-action primary !min-h-8 !px-3 !text-xs no-underline"
                    >
                      <lucide-icon name="play" [size]="12" aria-hidden="true"></lucide-icon>
                      <span>Vào học</span>
                    </a>

                    <button
                      type="button"
                      class="btn-pill-action outline !min-h-8 !px-2.5 !text-xs"
                      [disabled]="submitting()"
                      (click)="startMvs.emit(item)"
                      title="Bắt đầu phiên học ngắn 15 phút"
                    >
                      <lucide-icon name="zap" [size]="12" class="text-[var(--intelligence)]" aria-hidden="true"></lucide-icon>
                      <span>Phiên ngắn 15p</span>
                    </button>
                  }

                  <button
                    type="button"
                    class="btn-pill-action outline !min-h-8 !px-3 !text-xs"
                    (click)="selectBlock.emit(item)"
                  >
                    <span>Chi tiết</span>
                    <lucide-icon name="chevron-right" [size]="12" aria-hidden="true"></lucide-icon>
                  </button>
                </div>
              </article>
            }
          </div>
        </section>
      }
    </div>
  `,
})
export class ScheduleListViewComponent {
  readonly embedded = input<boolean>(false);
  readonly dayGroups = input<ScheduleDayGroup[]>([]);
  readonly selectedBlockId = input<string | null>(null);
  readonly submitting = input<boolean>(false);

  readonly selectBlock = output<WeeklyScheduleItemResponse>();
  readonly startMvs = output<WeeklyScheduleItemResponse>();

  formatRange(startIso: string, endIso: string): string {
    return formatLocalTimeRange(startIso, endIso);
  }

  getAccentColor(roadmapId: string): string {
    return getRoadmapAccent(roadmapId).borderColor;
  }

  getStatusDotColor(item: WeeklyScheduleItemResponse): string {
    if (this.isCompleted(item)) return 'var(--primary)';
    if (item.task?.is_overdue) return 'var(--error)';
    if (item.block_type?.toUpperCase() === 'MVS' || this.isStalled(item)) return 'var(--intelligence)';
    if (item.task?.is_blocked) return 'var(--warning)';
    if (item.block_status === 'CANCELLED') return 'var(--outline)';
    return 'var(--on-surface)';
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
        color: 'var(--intelligence)',
      };
    }
    if (item.block_type?.toUpperCase() === 'MVS') {
      return { label: 'Phiên ngắn 15p', color: 'var(--intelligence)' };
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
