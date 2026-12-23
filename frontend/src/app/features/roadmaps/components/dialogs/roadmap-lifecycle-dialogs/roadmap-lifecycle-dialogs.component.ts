import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  output,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
} from 'lucide-angular';
import {
  DominoDeadlineOverrun,
  buildDominoShiftOutcome,
} from '../../../../../shared/components/domino-outcome-notice/domino-outcome';
import { AlertBannerComponent } from '../../../../../shared/ui/alert-banner/alert-banner.component';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '../../../../../shared/utils/date-time';
import { AppToastService } from '../../../../../core/services/app-toast.service';
import { AuthService } from '../../../../../core/services/auth.service';
import { RoadmapService } from '../../../services/roadmap.service';
import {
  DominoShiftRoadmapResponse,
  PauseRoadmapRequest,
  RoadmapResponse,
  SoftOverflowWarningSchema,
} from '../../../models/roadmap.model';
import {
  AdaptationConfirmEvent,
  AdaptationModalDialogComponent,
} from '../adaptation-modal-dialog/adaptation-modal-dialog.component';

export type LifecycleRoadmap = Pick<RoadmapResponse, 'id' | 'title'>;

const LIFECYCLE_ERROR_MESSAGES_VI: Readonly<Record<string, string>> = {
  SOFT_OVERFLOW_CONFIRMATION_REQUIRED:
    'Lịch mới có buổi học cần nới thêm tối đa 30 phút cuối ngày. Vui lòng xem chi tiết và tích xác nhận để hoàn tất việc điều chỉnh lịch.',
  ACTIVE_STUDY_SESSION_BLOCKS_PAUSE:
    'Không thể tạm dừng vì lộ trình đang có phiên học diễn ra. Hãy kết thúc phiên học hiện tại trước.',
  ACTIVE_ROADMAP_LIMIT_EXCEEDED:
    'Bạn đã đạt giới hạn số lộ trình đang hoạt động cùng lúc theo gói tài khoản hiện tại.',
  INVALID_ROADMAP_STATE_TRANSITION:
    'Trạng thái hiện tại của lộ trình không hợp lệ để thực hiện thao tác này.',
  INVALID_PAUSE_DATE_RANGE:
    'Khoảng ngày tạm dừng không hợp lệ. Ngày bắt đầu phải từ hôm nay trở đi và ngày kết thúc không được trước ngày bắt đầu.',
};

function extractSoftOverflowWarnings(err: unknown): SoftOverflowWarningSchema[] {
  if (!(err instanceof HttpErrorResponse) || !err.error || typeof err.error !== 'object') {
    return [];
  }
  const body = err.error as Record<string, unknown>;
  const details =
    body['details'] && typeof body['details'] === 'object'
      ? (body['details'] as Record<string, unknown>)
      : null;
  const raw = body['soft_overflow_warnings'] ?? details?.['soft_overflow_warnings'];
  if (!Array.isArray(raw)) return [];
  const warnings: SoftOverflowWarningSchema[] = [];
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue;
    const rec = item as Record<string, unknown>;
    const taskIndex = typeof rec['task_index'] === 'number' ? rec['task_index'] : warnings.length;
    const taskTitle =
      typeof rec['task_title'] === 'string' && rec['task_title'].trim()
        ? rec['task_title'].trim()
        : `Nhiệm vụ #${taskIndex + 1}`;
    const scheduledDate = typeof rec['scheduled_date'] === 'string' ? rec['scheduled_date'] : '';
    const overflowMinutes = typeof rec['overflow_minutes'] === 'number' ? rec['overflow_minutes'] : 0;
    const message =
      typeof rec['message'] === 'string' && rec['message'].trim()
        ? rec['message'].trim()
        : `Tràn khung giờ +${overflowMinutes} phút (nới thêm tối đa 30 phút cuối ngày).`;
    warnings.push({
      task_index: taskIndex,
      task_title: taskTitle,
      scheduled_date: scheduledDate,
      overflow_minutes: overflowMinutes,
      message,
    });
  }
  return warnings;
}

function extractErrorCode(err: unknown): string | null {
  if (!(err instanceof HttpErrorResponse) || !err.error || typeof err.error !== 'object') {
    return null;
  }
  const code = (err.error as Record<string, unknown>)['code'];
  return typeof code === 'string' ? code : null;
}

/** Pause and resume dialogs (UC-22), shared by the roadmaps hub and the roadmap detail page. */
@Component({
  selector: 'app-roadmap-lifecycle-dialogs',
  standalone: true,
  imports: [
    FormsModule,
    Dialog,
    LucideAngularModule,
    AlertBannerComponent,
    AdaptationModalDialogComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ AlertTriangle, PauseCircle }),
    },
  ],
  templateUrl: './roadmap-lifecycle-dialogs.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RoadmapLifecycleDialogsComponent {
  private readonly roadmapService = inject(RoadmapService);
  private readonly authService = inject(AuthService);
  private readonly appToast = inject(AppToastService);
  private readonly destroyRef = inject(DestroyRef);

  /** Emits after a successful pause/resume, with the deadline overrun to surface (null when none). */
  readonly completed = output<DominoDeadlineOverrun | null>();

  // SCR-08 Resume Domino Shift Modal Dialog State
  readonly adaptationModalOpen = signal<boolean>(false);
  readonly adaptationRoadmapId = signal<string | null>(null);
  readonly adaptationRoadmapTitle = signal<string>('');
  readonly adaptationSubmitting = signal<boolean>(false);
  readonly adaptationError = signal<string | null>(null);
  readonly adaptationSoftOverflowRequired = signal<boolean>(false);
  readonly adaptationSoftOverflowWarnings = signal<SoftOverflowWarningSchema[]>([]);

  // UC-22 Pause Roadmap Dialog State
  private readonly initialTodayIso = formatIsoDateInTimeZone(
    new Date(),
    this.authService.currentUser()?.timezone,
  );
  private readonly pauseTodayIso = signal<string>(this.initialTodayIso);
  readonly pauseDialogOpen = signal<boolean>(false);
  readonly pauseRoadmapId = signal<string | null>(null);
  readonly pauseRoadmapTitle = signal<string>('');
  readonly pauseStartDate = signal<string>(this.initialTodayIso);
  readonly pauseEndDate = signal<string>(addDaysToIsoDateUtc(this.initialTodayIso, 7));
  readonly pauseReason = signal<string>('');
  readonly pauseSubmitting = signal<boolean>(false);
  readonly pauseError = signal<string | null>(null);
  readonly pauseSoftOverflowRequired = signal<boolean>(false);
  readonly pauseSoftOverflowWarnings = signal<SoftOverflowWarningSchema[]>([]);
  readonly pauseSoftOverflowConfirmed = signal<boolean>(false);

  readonly todayIso = computed<string>(() => {
    const tz = this.authService.currentUser()?.timezone;
    return this.pauseDialogOpen()
      ? this.pauseTodayIso()
      : formatIsoDateInTimeZone(new Date(), tz);
  });

  readonly pauseDateValidationError = computed<string | null>(() => {
    const start = this.pauseStartDate().trim();
    const end = this.pauseEndDate().trim();
    const today = this.todayIso();
    if (start && start < today) {
      return 'Ngày bắt đầu tạm dừng phải từ hôm nay trở đi.';
    }
    if (start && end && end < start) {
      return 'Ngày dự kiến học lại không được sớm hơn ngày bắt đầu tạm dừng.';
    }
    return null;
  });

  readonly isPauseSoftOverflowRequired = computed<boolean>(
    () => this.pauseSoftOverflowRequired() || this.pauseSoftOverflowWarnings().length > 0
  );

  readonly isPauseSubmitDisabled = computed<boolean>(() => {
    if (this.pauseSubmitting() || !this.pauseRoadmapId() || Boolean(this.pauseDateValidationError())) {
      return true;
    }
    if (this.isPauseSoftOverflowRequired() && !this.pauseSoftOverflowConfirmed()) {
      return true;
    }
    return false;
  });

  openPause(roadmap: LifecycleRoadmap): void {
    const today = formatIsoDateInTimeZone(new Date(), this.authService.currentUser()?.timezone);
    this.pauseTodayIso.set(today);
    this.pauseRoadmapId.set(roadmap.id);
    this.pauseRoadmapTitle.set(roadmap.title ?? '');
    this.pauseStartDate.set(today);
    this.pauseEndDate.set(addDaysToIsoDateUtc(today, 7));
    this.pauseReason.set('');
    this.pauseError.set(null);
    this.pauseSoftOverflowRequired.set(false);
    this.pauseSoftOverflowWarnings.set([]);
    this.pauseSoftOverflowConfirmed.set(false);
    this.pauseDialogOpen.set(true);
  }

  onPauseDialogVisibleChange(visible: boolean): void {
    if (!visible) {
      this.closePauseDialog();
    }
  }

  closePauseDialog(): void {
    if (this.pauseSubmitting()) {
      return;
    }
    this.pauseDialogOpen.set(false);
    this.pauseError.set(null);
    this.pauseSoftOverflowRequired.set(false);
    this.pauseSoftOverflowWarnings.set([]);
    this.pauseSoftOverflowConfirmed.set(false);
  }

  onPauseStartDateChange(value: string): void {
    this.pauseStartDate.set(value);
    this.resetPauseSoftOverflow();
  }

  onPauseEndDateChange(value: string): void {
    this.pauseEndDate.set(value);
    this.resetPauseSoftOverflow();
  }

  onPauseReasonChange(value: string): void {
    this.pauseReason.set(value);
    this.resetPauseSoftOverflow();
  }

  private resetPauseSoftOverflow(): void {
    if (this.isPauseSoftOverflowRequired()) {
      this.pauseSoftOverflowRequired.set(false);
      this.pauseSoftOverflowWarnings.set([]);
      this.pauseSoftOverflowConfirmed.set(false);
      this.pauseError.set(null);
    }
  }

  onConfirmPause(): void {
    const id = this.pauseRoadmapId();
    if (!id || this.isPauseSubmitDisabled()) {
      return;
    }

    const payload: PauseRoadmapRequest = {
      pause_start_date: this.pauseStartDate() || null,
      pause_end_date: this.pauseEndDate() || null,
      reason: this.pauseReason().trim() || null,
      confirm_soft_overflow: this.isPauseSoftOverflowRequired()
        ? this.pauseSoftOverflowConfirmed()
        : false,
    };

    this.executePause(id, payload);
  }

  private extractHttpErrorMessage(err: unknown, fallback: string): string {
    const code = extractErrorCode(err);
    if (code && LIFECYCLE_ERROR_MESSAGES_VI[code]) {
      return LIFECYCLE_ERROR_MESSAGES_VI[code];
    }
    if (err instanceof HttpErrorResponse) {
      const body = err.error;
      if (typeof body === 'string' && body.trim().length > 0) {
        return body.trim();
      }
      if (body && typeof body === 'object') {
        const record = body as Record<string, unknown>;
        if (typeof record['message'] === 'string' && record['message'].trim().length > 0) {
          return record['message'].trim();
        }
        if (typeof record['detail'] === 'string' && record['detail'].trim().length > 0) {
          return record['detail'].trim();
        }
      }
      if (typeof err.message === 'string' && err.message.trim().length > 0) {
        return err.message.trim();
      }
    }
    return fallback;
  }

  private executePause(id: string, payload: PauseRoadmapRequest): void {
    this.pauseSubmitting.set(true);
    this.pauseError.set(null);

    this.roadmapService
      .pauseRoadmap(id, payload)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          this.pauseSubmitting.set(false);
        })
      )
      .subscribe({
        next: (res: DominoShiftRoadmapResponse) => {
          this.pauseDialogOpen.set(false);
          this.pauseError.set(null);
          this.pauseSoftOverflowRequired.set(false);
          this.pauseSoftOverflowWarnings.set([]);
          this.pauseSoftOverflowConfirmed.set(false);

          const outcome = buildDominoShiftOutcome(res);
          if (outcome.overrun === null) {
            const shiftedCount = res.domino_shift_summary?.affected_tasks_count ?? 0;
            const title = res.title || this.pauseRoadmapTitle();
            const baseDetail = `Lộ trình "${title}" đã tạm dừng và đẩy lùi ${shiftedCount} buổi học (không tính vào giới hạn dời lịch trong tuần).`;
            if (outcome.notes.length > 0) {
              this.appToast.warn('Đã tạm dừng lộ trình', `${baseDetail} ${outcome.notes.join(' ')}`);
            } else {
              this.appToast.info('Đã tạm dừng lộ trình', baseDetail);
            }
          }
          this.completed.emit(outcome.overrun);
        },
        error: (err: unknown) => {
          const code = extractErrorCode(err);
          const warnings = extractSoftOverflowWarnings(err);
          const detail = this.extractHttpErrorMessage(
            err,
            'Không thể tạm dừng lộ trình. Vui lòng thử lại.'
          );

          if (code === 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED') {
            this.pauseSoftOverflowRequired.set(true);
            this.pauseSoftOverflowWarnings.set(warnings);
            this.pauseSoftOverflowConfirmed.set(false);
            this.pauseError.set(detail);
            return;
          }

          this.pauseSoftOverflowRequired.set(false);
          this.pauseSoftOverflowWarnings.set([]);
          this.pauseSoftOverflowConfirmed.set(false);
          this.pauseError.set(detail);
        },
      });
  }

  openResume(roadmap: LifecycleRoadmap): void {
    this.adaptationRoadmapId.set(roadmap.id);
    this.adaptationRoadmapTitle.set(roadmap.title ?? '');
    this.adaptationError.set(null);
    this.adaptationSoftOverflowRequired.set(false);
    this.adaptationSoftOverflowWarnings.set([]);
    this.adaptationModalOpen.set(true);
  }

  closeAdaptationModal(): void {
    if (this.adaptationSubmitting()) {
      return;
    }
    this.adaptationModalOpen.set(false);
    this.adaptationError.set(null);
    this.adaptationSoftOverflowRequired.set(false);
    this.adaptationSoftOverflowWarnings.set([]);
  }

  onConfirmAdaptation(event: AdaptationConfirmEvent): void {
    const id = event.roadmapId ?? this.adaptationRoadmapId();
    if (!id) {
      this.adaptationError.set('Chưa xác định được lộ trình cần kích hoạt lại.');
      return;
    }
    this.executeResume(id, Boolean(event.confirmSoftOverflow));
  }

  private executeResume(id: string, confirmSoftOverflow = false): void {
    this.adaptationSubmitting.set(true);
    this.adaptationError.set(null);

    this.roadmapService
      .resumeRoadmap(id, { confirm_soft_overflow: confirmSoftOverflow })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          this.adaptationSubmitting.set(false);
        })
      )
      .subscribe({
        next: (res: DominoShiftRoadmapResponse) => {
          this.adaptationModalOpen.set(false);
          this.adaptationError.set(null);
          this.adaptationSoftOverflowRequired.set(false);
          this.adaptationSoftOverflowWarnings.set([]);

          const outcome = buildDominoShiftOutcome(res);
          if (outcome.overrun === null) {
            const shiftedCount = res.domino_shift_summary?.affected_tasks_count ?? 0;
            const title = res.title || this.adaptationRoadmapTitle();
            const baseDetail = `Lịch học của "${title}" đã được điều chỉnh (${shiftedCount} buổi học, không tính vào giới hạn dời lịch trong tuần).`;
            if (outcome.notes.length > 0) {
              this.appToast.warn('Đã kích hoạt lại lộ trình', `${baseDetail} ${outcome.notes.join(' ')}`);
            } else {
              this.appToast.success('Đã kích hoạt lại lộ trình', baseDetail);
            }
          }
          this.completed.emit(outcome.overrun);
        },
        error: (err: unknown) => {
          const code = extractErrorCode(err);
          const warnings = extractSoftOverflowWarnings(err);
          const detail = this.extractHttpErrorMessage(
            err,
            'Không thể kích hoạt lại lộ trình. Vui lòng thử lại.'
          );

          if (code === 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED') {
            this.adaptationSoftOverflowRequired.set(true);
            this.adaptationSoftOverflowWarnings.set(warnings);
            this.adaptationError.set(detail);
            return;
          }

          this.adaptationSoftOverflowRequired.set(false);
          this.adaptationSoftOverflowWarnings.set([]);
          this.adaptationError.set(detail);
        },
      });
  }
}
