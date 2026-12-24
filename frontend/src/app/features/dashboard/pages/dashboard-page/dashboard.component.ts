import {
  Component,
  DestroyRef,
  OnInit,
  inject,
  ChangeDetectionStrategy,
  HostListener,
  signal,
  computed,
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { NgTemplateOutlet } from '@angular/common';
import { BreakpointObserver } from '@angular/cdk/layout';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { finalize, map } from 'rxjs';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  Plus,
} from 'lucide-angular';
import { AuthService } from '@core/services/auth.service';
import { AvailabilityService } from '@core/services/availability.service';
import { AppToastService } from '@core/services/app-toast.service';
import { parseHttpErrorMessage } from '@core/utils/error-parser.util';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { SkeletonLoaderComponent } from '@shared/ui/skeleton-loader/skeleton-loader.component';
import { DashboardService } from '../../data/dashboard.service';
import { DashboardDataState } from '../../models/dashboard.model';
import { DashboardKpiGridComponent } from '../../ui/dashboard-kpi-grid/dashboard-kpi-grid.component';
import { DashboardWeeklyGridComponent } from '../../ui/dashboard-weekly-grid/dashboard-weekly-grid.component';
import { DashboardEmptyStateComponent } from '../../ui/dashboard-empty-state/dashboard-empty-state.component';
import { DashboardActivityChartComponent } from '../../ui/dashboard-activity-chart/dashboard-activity-chart.component';
import { DashboardActiveRoadmapsComponent } from '../../ui/dashboard-active-roadmaps/dashboard-active-roadmaps.component';
import { DashboardTodayQueueComponent } from '../../ui/dashboard-today-queue/dashboard-today-queue.component';
import { DashboardAiInsightsComponent } from '../../ui/dashboard-ai-insights/dashboard-ai-insights.component';
import { DashboardPeriodicReviewsComponent } from '../../ui/dashboard-periodic-reviews/dashboard-periodic-reviews.component';
import { StarterTemplate } from '@shared/ui/blueprint-empty-state/blueprint-empty-state.component';
import { PlanningStep, PriorKnowledgeLevel } from '../../../roadmaps/models/roadmap.model';
import { RoadmapService } from '../../../roadmaps/services/roadmap.service';
import { RoadmapWizardHostComponent } from '../../../roadmaps/components/dialogs/roadmap-wizard-host/roadmap-wizard-host.component';
import {
  AdaptationConfirmEvent,
  AdaptationModalDialogComponent,
} from '../../../roadmaps/components/dialogs/adaptation-modal-dialog/adaptation-modal-dialog.component';
import { PrerequisiteAvailabilityDialogComponent } from '../../../roadmaps/components/dialogs/prerequisite-availability-dialog/prerequisite-availability-dialog.component';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    NgTemplateOutlet,
    LucideAngularModule,
    DashboardKpiGridComponent,
    DashboardWeeklyGridComponent,
    DashboardEmptyStateComponent,
    DashboardActivityChartComponent,
    DashboardActiveRoadmapsComponent,
    DashboardTodayQueueComponent,
    DashboardAiInsightsComponent,
    DashboardPeriodicReviewsComponent,
    ErrorStateComponent,
    PageHeaderComponent,
    SkeletonLoaderComponent,
    RoadmapWizardHostComponent,
    AdaptationModalDialogComponent,
    PrerequisiteAvailabilityDialogComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ Plus }),
    },
  ],
  templateUrl: './dashboard.component.html',
  styles: [':host { display: block; width: 100%; }'],
})
export class DashboardComponent implements OnInit {
  readonly authService = inject(AuthService);
  readonly dashboardService = inject(DashboardService);
  readonly availabilityService = inject(AvailabilityService);
  readonly roadmapService = inject(RoadmapService);
  readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly appToast = inject(AppToastService);

  readonly currentUser = this.authService.currentUser;
  readonly summary = this.dashboardService.summary;
  readonly currentState = this.dashboardService.currentState;
  readonly isLoading = this.dashboardService.isLoading;
  readonly summaryError = this.dashboardService.error;
  readonly weekOffset = this.dashboardService.weekOffset;
  readonly isDesktop = toSignal(
    inject(BreakpointObserver).observe('(min-width: 1024px)').pipe(map(state => state.matches)),
    { initialValue: false },
  );

  readonly isNewUser = computed(() => {
    return this.currentState() === 'new-user' || (this.summary()?.activeRoadmaps?.length ?? 0) === 0;
  });

  // Prerequisite Availability Dialog State
  readonly prerequisiteDialogOpen = signal<boolean>(false);

  // 5-Step Wizard Dialog State
  readonly wizardOpen = signal<boolean>(false);
  readonly wizardStep = signal<PlanningStep>(1);
  readonly wizardInitialTitle = signal<string>('');
  readonly wizardInitialLevel = signal<PriorKnowledgeLevel>('BEGINNER');
  readonly wizardInitialWeeklyHours = signal<number>(12);

  // SCR-08 Adaptation Modal Dialog State
  readonly adaptationModalOpen = signal<boolean>(false);
  readonly adaptationSubmitting = signal<boolean>(false);
  readonly adaptationError = signal<string | null>(null);

  readonly adaptationContext = computed(() => {
    const currentSummary = this.summary();
    const primaryRoadmap = currentSummary.activeRoadmaps[0] ?? null;
    const rawDeadline = primaryRoadmap?.deadline ?? '';
    const currentDeadline =
      rawDeadline && rawDeadline !== 'Chưa xác định' ? rawDeadline : '';
    return {
      roadmapId: primaryRoadmap?.id ?? null,
      roadmapTitle: primaryRoadmap?.title ?? '',
      missedSessionsCount: currentSummary.adaptationStatus.affectedTasksCount ?? 0,
      currentDeadline,
    };
  });

  ngOnInit(): void {
    if (!this.currentUser()?.email) {
      this.authService.initAuth();
    }
    this.loadSummary();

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

  onStateChange(state: DashboardDataState): void {
    this.dashboardService.setState(state);
  }

  onWeekOffsetChange(offset: number): void {
    this.dashboardService.setWeekOffset(offset);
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
    const state = this.currentState();
    if (state === 'new-user' || state === 'unscheduled') {
      this.dashboardService.setState('normal');
    }
    this.appToast.success(
      'Đã áp dụng lịch học chính thức',
      'Lộ trình mới đã sẵn sàng trong không gian học tập.'
    );
    this.loadSummary();
  }

  loadSummary(): void {
    this.dashboardService.loadSummary().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  onSelectStarterTemplate(tpl: StarterTemplate): void {
    this.checkAvailabilityAndProceed(() => {
      this.wizardInitialTitle.set(tpl.title);
      this.wizardInitialLevel.set(tpl.knowledgeLevel ?? 'BEGINNER');
      this.wizardInitialWeeklyHours.set(tpl.hoursPerWeek ?? 12);
      this.wizardStep.set(1);
      this.wizardOpen.set(true);
    });
  }

  openAdaptationModal(): void {
    this.adaptationError.set(null);
    this.adaptationModalOpen.set(true);
  }

  closeAdaptationModal(): void {
    if (this.adaptationSubmitting()) {
      return;
    }
    this.adaptationModalOpen.set(false);
    this.adaptationError.set(null);
  }

  onConfirmAdaptation(event: AdaptationConfirmEvent): void {
    if (event.strategy === 'BACKLOG_PAUSE') {
      this.adaptationModalOpen.set(false);
      this.adaptationError.set(null);
      this.appToast.info(
        'Mở trang Thời khóa biểu',
        'Bạn có thể đưa nhiệm vụ vào Hàng chờ hoặc thiết lập lịch Tạm dừng lộ trình tại màn hình Thời khóa biểu.'
      );
      this.router.navigate(['/schedule']);
      return;
    }

    const roadmapId = event.roadmapId ?? this.adaptationContext().roadmapId;
    if (!roadmapId) {
      this.adaptationError.set(
        'Chưa tìm thấy lộ trình học tập đang hoạt động để tạo bản nháp tối ưu lại lịch trình.'
      );
      return;
    }

    this.adaptationSubmitting.set(true);
    this.adaptationError.set(null);

    const strategyDetail =
      event.strategy === 'COMPACT_REBALANCE'
        ? 'Bản nháp nén lịch bù vào cuối tuần đã sẵn sàng để bạn so sánh thay đổi và bấm Áp dụng trước khi đổi lịch chính thức.'
        : 'Bản nháp AI tối ưu lại lịch học theo khung giờ rảnh đã sẵn sàng để bạn so sánh thay đổi và bấm Áp dụng.';

    this.roadmapService
      .reoptimizeSchedule(roadmapId)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          this.adaptationSubmitting.set(false);
        })
      )
      .subscribe({
        next: () => {
          this.adaptationModalOpen.set(false);
          this.adaptationError.set(null);
          this.appToast.info(
            'Đã tạo bản nháp tối ưu lại lịch',
            strategyDetail
          );
          this.router.navigate(['/roadmaps', roadmapId], { queryParams: { view: 'draft' } });
        },
        error: (err: unknown) => {
          this.adaptationError.set(
            parseHttpErrorMessage(
              err,
              'Không thể tạo bản nháp tái tối ưu lịch học. Vui lòng thử lại.'
            )
          );
        },
      });
  }

  signOut(): void {
    this.authService.signOut();
    this.appToast.info(
      'Đã đăng xuất',
      'Phiên làm việc của bạn đã kết thúc an toàn.'
    );
    this.router.navigate(['/sign-in']);
  }

  @HostListener('window:keydown', ['$event'])
  handleKeyboardEvent(event: KeyboardEvent): void {
    const target = event.target as HTMLElement;
    const tagName = target?.tagName?.toLowerCase();
    const isInput =
      tagName === 'input' ||
      tagName === 'textarea' ||
      tagName === 'select' ||
      target?.isContentEditable;

    if (isInput || this.wizardOpen() || this.adaptationModalOpen()) return;

    if (event.code === 'Space' && !event.repeat) {
      event.preventDefault();
      this.router.navigate(['/workspace']);
    }
  }
}
