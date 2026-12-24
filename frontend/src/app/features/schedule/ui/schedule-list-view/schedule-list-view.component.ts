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
} from '../../models/schedule.model';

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
  templateUrl: './schedule-list-view.component.html',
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
