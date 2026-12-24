import {
  Component,
  ChangeDetectionStrategy,
  input,
  output,
  HostListener,
  computed,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  X,
  Clock,
  Calendar,
  BookOpen,
  Timer,
  Play,
  Check,
  Zap,
  GraduationCap,
} from 'lucide-angular';
import { DashboardScheduleBlock } from '../../../models/dashboard.model';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '@shared/ui/task-resource-list/task-resource.utils';

@Component({
  selector: 'app-schedule-block-detail-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [CommonModule, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        X,
        Clock,
        Calendar,
        BookOpen,
        Timer,
        Play,
        Check,
        Zap,
        GraduationCap,
      }),
    },
  ],
  templateUrl: './schedule-block-detail-dialog.component.html',
})
export class ScheduleBlockDetailDialogComponent {
  readonly open = input<boolean>(false);
  readonly block = input<DashboardScheduleBlock | null>(null);

  readonly closeDialog = output<void>();
  readonly startSession = output<DashboardScheduleBlock>();

  @HostListener('document:keydown.escape')
  handleEscape(): void {
    if (this.open()) {
      this.onClose();
    }
  }

  readonly hasTaskResources = computed<boolean>(
    () => normalizeTaskResources(this.block()?.learningResources).length > 0
  );

  readonly durationMinutes = computed(() => {
    const b = this.block();
    if (!b) return 0;
    if (b.durationMinutes && b.durationMinutes > 0) return b.durationMinutes;
    const [sh, sm] = b.startTime.split(':').map(Number);
    const [eh, em] = b.endTime.split(':').map(Number);
    return Math.max(0, (eh * 60 + em) - (sh * 60 + sm));
  });

  readonly pomodoroEstimate = computed(() => {
    const b = this.block();
    if (!b) return 1;
    if (b.pomodoroCount && b.pomodoroCount > 0) return b.pomodoroCount;
    return Math.max(1, Math.round(this.durationMinutes() / 30));
  });

  getDayName(b: DashboardScheduleBlock): string {
    const days: Record<number, string> = {
      1: 'Thứ Hai',
      2: 'Thứ Ba',
      3: 'Thứ Tư',
      4: 'Thứ Năm',
      5: 'Thứ Sáu',
      6: 'Thứ Bảy',
      7: 'Chủ Nhật',
    };
    return days[b.dayOfWeek] ?? b.dayLabel ?? 'Thứ trong tuần';
  }

  getRoadmapName(b: DashboardScheduleBlock): string {
    if (b.code === 'RD-IELTS-75') return 'IELTS Academic 7.5';
    if (b.code === 'RD-GO-HEX') return 'Go Hexagonal Architecture';
    return b.code || 'Lộ trình học tập';
  }

  onBackdropClick(event: MouseEvent): void {
    if (event.target === event.currentTarget) {
      this.onClose();
    }
  }

  onClose(): void {
    this.closeDialog.emit();
  }

  onStart(): void {
    const b = this.block();
    if (b) {
      this.startSession.emit(b);
    }
  }
}
