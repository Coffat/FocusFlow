import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { DominoOutcomeNoticeComponent } from '../../../../shared/components/domino-outcome-notice/domino-outcome-notice.component';
import {
  DominoDeadlineOverrun,
  buildDominoShiftOutcome,
} from '../../../../shared/components/domino-outcome-notice/domino-outcome';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  LUCIDE_ICONS,
  LayoutGrid,
  List,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  Plus,
  Search,
  SearchX,
  X,
} from 'lucide-angular';
import { RoadmapService } from '../../services/roadmap.service';
import { RoadmapReportService, RoadmapReportSummary } from '../../../../core/services/roadmap-report.service';
import { AuthService } from '../../../../core/services/auth.service';
import { AvailabilityService } from '../../../../core/services/availability.service';
import { AppToastService } from '../../../../core/services/app-toast.service';
import {
  DominoShiftRoadmapResponse,
  PauseRoadmapRequest,
  PlanningStep,
  PriorKnowledgeLevel,
  RoadmapResponse,
  SoftOverflowWarningSchema,
} from '../../models/roadmap.model';
import { KpiCardComponent } from '../../../../shared/components/kpi-card/kpi-card.component';
import { RoadmapCardComponent } from '../../../../shared/components/roadmap-card/roadmap-card.component';
import { AlertBannerComponent } from '../../../../shared/ui/alert-banner/alert-banner.component';
import { PageHeaderComponent } from '../../../../shared/ui/page-header/page-header.component';
import {
  BlueprintEmptyStateComponent,
  DEFAULT_STARTER_TEMPLATES,
  StarterTemplate,
} from '../../../../shared/components/blueprint-empty-state/blueprint-empty-state.component';
import { RoadmapWizardHostComponent } from '../dialogs/roadmap-wizard-host/roadmap-wizard-host.component';
import {
  AdaptationConfirmEvent,
  AdaptationModalDialogComponent,
} from '../dialogs/adaptation-modal-dialog/adaptation-modal-dialog.component';
import { PrerequisiteAvailabilityDialogComponent } from '../dialogs/prerequisite-availability-dialog/prerequisite-availability-dialog.component';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '../../../../shared/utils/date-time';

export type RoadmapStatusFilter = 'ALL' | 'ACTIVE' | 'PAUSED' | 'COMPLETED';
export type ViewMode = 'grid' | 'list';

const HUB_DOMAIN_ERROR_MESSAGES_VI: Readonly<Record<string, string>> = {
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

@Component({
  selector: 'app-roadmaps-hub',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    Dialog,
    LucideAngularModule,
    PageHeaderComponent,
    KpiCardComponent,
    RoadmapCardComponent,
    BlueprintEmptyStateComponent,
    RoadmapWizardHostComponent,
    AdaptationModalDialogComponent,
    PrerequisiteAvailabilityDialogComponent,
    DominoOutcomeNoticeComponent,
    AlertBannerComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        LayoutGrid,
        List,
        PauseCircle,
        Plus,
        Search,
        SearchX,
        X,
      }),
    },
  ],
  templateUrl: './roadmaps-hub.component.html',
  styleUrl: './roadmaps-hub.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RoadmapsHubComponent implements OnInit {
  readonly roadmapService = inject(RoadmapService);
  private readonly analyticsService = inject(RoadmapReportService);
  readonly reportRoadmapId = signal<string | null>(null);
  readonly reportSummary = signal<RoadmapReportSummary | null>(null);
  readonly reportLoading = signal(false);
  readonly reportError = signal<string | null>(null);

  openReport(roadmapId: string): void {
    this.reportRoadmapId.set(roadmapId);
    this.reportSummary.set(null);
    this.reportError.set(null);
    this.reportLoading.set(true);
    this.analyticsService.getSummary(roadmapId).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (summary) => {
        if (this.reportRoadmapId() === roadmapId) this.reportSummary.set(summary);
        this.reportLoading.set(false);
      },
      error: () => {
        if (this.reportRoadmapId() === roadmapId) this.reportError.set('Không thể tải báo cáo. Vui lòng thử lại.');
        this.reportLoading.set(false);
      },
    });
  }
  readonly authService = inject(AuthService);
  readonly availabilityService = inject(AvailabilityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });
  private readonly appToast = inject(AppToastService);

  readonly activeFilter = signal<RoadmapStatusFilter>('ALL');
  /** Actionable deadline overrun from the latest Domino Shift (UC-22); null when none. */
  readonly dominoOverrun = signal<DominoDeadlineOverrun | null>(null);
  readonly searchQuery = signal<string>('');
  readonly viewMode = signal<ViewMode>('grid');

  // Prerequisite Availability Dialog State
  readonly prerequisiteDialogOpen = signal<boolean>(false);

  // 5-Step Wizard Dialog State
  readonly wizardOpen = signal<boolean>(false);
  readonly wizardStep = signal<PlanningStep>(1);
  readonly wizardInitialTitle = signal<string>('');
  readonly wizardInitialLevel = signal<PriorKnowledgeLevel>('BEGINNER');
  readonly wizardInitialWeeklyHours = signal<number>(12);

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

  readonly starterTemplates: readonly StarterTemplate[] = DEFAULT_STARTER_TEMPLATES;

  readonly currentUser = this.authService.currentUser;

  readonly userInitials = computed<string>(() => {
    const user = this.currentUser();
    if (!user || !user.fullName) {
      return 'SV';
    }
    const parts = user.fullName.trim().split(/\s+/);
    if (parts.length === 1) {
      return parts[0].slice(0, 2).toUpperCase();
    }
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  });

  readonly totalCount = computed<number>(() => this.roadmapService.roadmaps().length);

  readonly activeCount = computed<number>(
    () => this.roadmapService.roadmaps().filter(r => r.status === 'ACTIVE').length
  );

  readonly pausedCount = computed<number>(
    () => this.roadmapService.roadmaps().filter(r => r.status === 'PAUSED').length
  );

  readonly completedCount = computed<number>(
    () => this.roadmapService.roadmaps().filter(r => r.status === 'COMPLETED').length
  );

  readonly filteredRoadmaps = computed<RoadmapResponse[]>(() => {
    const list = this.roadmapService.roadmaps();
    const filter = this.activeFilter();
    const query = this.searchQuery().trim().toLowerCase();

    const matches = list.filter(item => {
      if (filter === 'ACTIVE' && item.status !== 'ACTIVE') return false;
      if (filter === 'PAUSED' && item.status !== 'PAUSED') return false;
      if (filter === 'COMPLETED' && item.status !== 'COMPLETED') return false;

      if (query) {
        const titleMatch = item.title?.toLowerCase().includes(query) ?? false;
        const descMatch = item.description?.toLowerCase().includes(query) ?? false;
        if (!titleMatch && !descMatch) return false;
      }

      return true;
    });
    return filter === 'ALL'
      ? matches.sort((first, second) => Number(second.status === 'ACTIVE') - Number(first.status === 'ACTIVE'))
      : matches;
  });

  readonly roadmapCards = computed(() => {
    const progress = this.roadmapService.taskProgress();
    return this.filteredRoadmaps().map(roadmap =>
      progress
        ? { ...roadmap, ...(progress.get(roadmap.id) ?? { completedTasks: 0, totalTasks: 0 }) }
        : roadmap
    );
  });

  ngOnInit(): void {
    this.roadmapService.loadRoadmaps();
    this.roadmapService.loadTaskProgress();

    const autoOpen = this.route.snapshot.queryParamMap.get('autoOpen');
    if (autoOpen === 'true') {
      this.openCreateWizard(1);
      const queryParams = { ...this.route.snapshot.queryParams };
      delete queryParams['autoOpen'];
      this.router.navigate([], {
        relativeTo: this.route,
        queryParams,
        replaceUrl: true,
      });
    }
  }

  checkAvailabilityAndProceed(action: () => void): void {
    this.availabilityService.checkPrerequisites((ready) => {
      if (!ready) {
        this.prerequisiteDialogOpen.set(true);
      } else {
        action();
      }
    });
  }

  closePrerequisiteDialog(): void {
    this.prerequisiteDialogOpen.set(false);
  }

  setFilter(filter: RoadmapStatusFilter): void {
    this.activeFilter.set(filter);
  }

  setViewMode(mode: ViewMode): void {
    this.viewMode.set(mode);
  }

  onSearchChange(query: string): void {
    this.searchQuery.set(query);
  }

  getTags(roadmap: RoadmapResponse): string[] {
    const title = (roadmap.title || '').toLowerCase();
    if (title.includes('fastapi') || title.includes('python')) {
      return ['Backend', 'Python', 'Hexagonal Architecture'];
    }
    if (title.includes('aws') || title.includes('cloud')) {
      return ['Cloud', 'DevOps', 'AWS'];
    }
    if (title.includes('angular') || title.includes('frontend')) {
      return ['Frontend', 'Angular 21', 'TypeScript'];
    }
    if (title.includes('ielts') || title.includes('english')) {
      return ['Ngoại ngữ', 'IELTS', 'Academic'];
    }
    return ['Lộ trình', 'Tự học', 'AI Powered'];
  }

  openCreateWizard(step: PlanningStep = 1): void {
    this.checkAvailabilityAndProceed(() => {
      this.wizardInitialTitle.set('');
      this.wizardInitialLevel.set('BEGINNER');
      this.wizardInitialWeeklyHours.set(12);
      this.wizardStep.set(step);
      this.wizardOpen.set(true);
    });
  }

  closeCreateWizard(): void {
    this.wizardOpen.set(false);
  }

  onRoadmapApplied(_roadmapId: string): void {
    this.wizardOpen.set(false);
    if (this.activeFilter() !== 'ALL') {
      this.activeFilter.set('ALL');
    }
    this.appToast.success(
      'Áp dụng lộ trình thành công',
      'Lộ trình học tập mới đã được kích hoạt và đồng bộ vào danh sách.'
    );
    if (!this.roadmapService.loading()) {
      this.roadmapService.loadRoadmaps();
    }
    this.roadmapService.loadTaskProgress();
  }

  onSelectTemplate(tpl: StarterTemplate): void {
    this.checkAvailabilityAndProceed(() => {
      this.wizardInitialTitle.set(tpl.title);
      this.wizardInitialLevel.set(tpl.knowledgeLevel ?? 'BEGINNER');
      this.wizardInitialWeeklyHours.set(tpl.hoursPerWeek ?? 12);
      this.wizardStep.set(1);
      this.wizardOpen.set(true);
    });
  }

  onCreateCustomRoadmap(): void {
    this.openCreateWizard(1);
  }

  onPauseRoadmap(id: string): void {
    const target = this.roadmapService.roadmaps().find(r => r.id === id) ?? null;
    const today = formatIsoDateInTimeZone(new Date(), this.currentUser()?.timezone);
    this.pauseTodayIso.set(today);
    this.pauseRoadmapId.set(id);
    this.pauseRoadmapTitle.set(target?.title ?? '');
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
    if (code && HUB_DOMAIN_ERROR_MESSAGES_VI[code]) {
      return HUB_DOMAIN_ERROR_MESSAGES_VI[code];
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
          this.dominoOverrun.set(outcome.overrun);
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
          this.roadmapService.loadRoadmaps();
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

  onResumeRoadmap(id: string): void {
    this.openAdaptationModal(id);
  }

  openAdaptationModal(roadmapId?: string): void {
    const list = this.roadmapService.roadmaps();
    const requested = roadmapId ? list.find(r => r.id === roadmapId) ?? null : null;
    const target =
      (requested && requested.status === 'PAUSED' ? requested : null) ??
      (!roadmapId ? list.find(r => r.status === 'PAUSED') ?? null : null);

    if (!target) {
      return;
    }

    this.adaptationRoadmapId.set(target.id);
    this.adaptationRoadmapTitle.set(target.title ?? '');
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
          this.dominoOverrun.set(outcome.overrun);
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
          this.roadmapService.loadRoadmaps();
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

  /** Opens the Schedule adaptation drawer where the learner creates a re-optimized DRAFT. */
  onReoptimizeAfterOverrun(roadmapId: string): void {
    this.dominoOverrun.set(null);
    void this.router.navigate(['/schedule'], { queryParams: { adapt: roadmapId } });
  }

  onArchiveRoadmap(id: string): void {
    if (this.confirmationService) {
      this.confirmationService.confirm({
        header: 'Xác nhận Lưu trữ Lộ trình',
        message:
          'Lưu trữ lộ trình này? Lộ trình sẽ chuyển sang chế độ chỉ đọc và không nhận thêm lịch học mới.',
        acceptLabel: 'Lưu trữ',
        rejectLabel: 'Hủy bỏ',
        acceptButtonStyleClass: 'p-button-danger',
        accept: () => {
          this.executeArchive(id);
        },
      });
    } else {
      this.executeArchive(id);
    }
  }

  private executeArchive(id: string): void {
    this.roadmapService.archiveRoadmap(id, {
      onSuccess: () => {
        this.appToast.info('Đã lưu trữ', 'Lộ trình đã được lưu trữ thành công.');
      },
      onError: (detail: string) => {
        this.appToast.error('Lưu trữ thất bại', detail);
      },
    });
  }
}
