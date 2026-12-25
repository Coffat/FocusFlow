import { presentClarification } from '../../utils/clarification.presenter';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  linkedSignal,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';
import {
  Archive,
  ArrowDown,
  ArrowLeft,
  ArrowLeftRight,
  ArrowRight,
  ArrowUp,
  BadgeCheck,
  Brain,
  BrainCircuit,
  Briefcase,
  CalendarDays,
  CalendarX,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  ChevronUp,
  Circle,
  CircleAlert,
  CircleCheck,
  CircleHelp,
  CircleX,
  Clock,
  FastForward,
  Flag,
  GraduationCap,
  History,
  Info,
  LUCIDE_ICONS,
  List,
  ListChecks,
  ListPlus,
  LoaderCircle,
  LucideAngularModule,
  LucideIconProvider,
  Medal,
  MessagesSquare,
  MoreHorizontal,
  PauseCircle,
  Play,
  Plus,
  RefreshCcw,
  RefreshCw,
  Rocket,
  Route,
  Save,
  SearchCheck,
  SlidersHorizontal,
  Sparkles,
  Timer,
  Trash2,
  TrendingUp,
  TriangleAlert,
  Wrench,
  X,
} from 'lucide-angular';
import { RoadmapService } from '../../data/roadmap.service';
import { AvailabilityService } from '@core/services/availability.service';
import { AppConfirmService } from '@core/services/app-confirm.service';
import { AppToastService } from '@core/services/app-toast.service';
import { HasPendingChanges } from '@core/guards/pending-changes.guard';
import { AlertBannerComponent } from '@shared/ui/alert-banner/alert-banner.component';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { BadgeDirective, BadgeVariant } from '@shared/ui/badge/badge.directive';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import {
  LearningResourcePayload,
  normalizeTaskResources,
} from '@shared/ui/task-resource-list/task-resource.utils';
import {
  ClarificationAnswerItem,
  MilestoneResponse,
  PlanningStep,
  PriorKnowledgeLevel,
  ProposedTaskItemSchema,
  ResetRitualRequest,
  RoadmapDetailResponse,
  formatEffortMinutes,
} from '../../models/roadmap.model';
import { FitCapacityScopePanelComponent } from '../../ui/fit-capacity-scope-panel/fit-capacity-scope-panel.component';
import { ProveModeService } from '../../data/prove-mode.service';
import { ProveModeDialogComponent } from '../../ui/dialogs/prove-mode-dialog/prove-mode-dialog.component';
import { RoadmapLifecycleDialogsComponent } from '../../ui/dialogs/roadmap-lifecycle-dialogs/roadmap-lifecycle-dialogs.component';
import { DominoOutcomeNoticeComponent } from '@shared/ui/domino-outcome-notice/domino-outcome-notice.component';
import { DominoDeadlineOverrun } from '@shared/ui/domino-outcome-notice/domino-outcome';
import { RoadmapTreeCanvasComponent } from '../../ui/roadmap-tree/roadmap-tree-canvas/roadmap-tree-canvas.component';
import { RoadmapNodeDetailDialogComponent } from '../../ui/roadmap-tree/roadmap-node-detail-dialog/roadmap-node-detail-dialog.component';
import {
  RoadmapTreeDetailTarget,
  RoadmapTreeMilestoneNode,
  RoadmapTreeProveSummary,
  RoadmapTreeTaskNode,
  buildOfficialTreeMilestones,
} from '../../ui/roadmap-tree/shared/roadmap-tree.models';
import { WhatIfDialogComponent } from '../../ui/dialogs/what-if-dialog/what-if-dialog.component';
import { ResetRitualDialogComponent } from '../../ui/dialogs/reset-ritual-dialog/reset-ritual-dialog.component';
import { ScheduleScenarioCardComponent } from '../../ui/schedule-scenario-card/schedule-scenario-card.component';
import { formatSessionTime } from '@shared/utils/date-time';

interface OfficialMilestoneTaskGroup {
  readonly milestone: MilestoneResponse;
  readonly tasks: NonNullable<RoadmapDetailResponse['scheduled_tasks']>;
}

interface OfficialDisplayPhaseGroup {
  readonly key: string;
  readonly showPhaseHeader: boolean;
  readonly phaseOrder: number;
  readonly phaseName: string;
  readonly milestones: OfficialMilestoneTaskGroup[];
  readonly totalTasks: number;
  readonly totalMinutes: number;
}

@Component({
  selector: 'app-roadmap-page',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    Dialog,
    LucideAngularModule,
    PageHeaderComponent,
    AlertBannerComponent,
    BadgeDirective,
    FitCapacityScopePanelComponent,
    ProveModeDialogComponent,
    RoadmapLifecycleDialogsComponent,
    DominoOutcomeNoticeComponent,
    TaskResourceListComponent,
    RoadmapTreeCanvasComponent,
    RoadmapNodeDetailDialogComponent,
    WhatIfDialogComponent,
    ResetRitualDialogComponent,
    ScheduleScenarioCardComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Archive,
        ArrowDown,
        ArrowLeft,
        ArrowLeftRight,
        ArrowRight,
        ArrowUp,
        BadgeCheck,
        Brain,
        BrainCircuit,
        Briefcase,
        CalendarDays,
        CalendarX,
        ChartNoAxesCombined,
        Check,
        ChevronDown,
        ChevronUp,
        Circle,
        CircleAlert,
        CircleCheck,
        CircleHelp,
        CircleX,
        Clock,
        FastForward,
        Flag,
        GraduationCap,
        History,
        Info,
        List,
        ListChecks,
        ListPlus,
        LoaderCircle,
        Medal,
        MessagesSquare,
        MoreHorizontal,
        PauseCircle,
        Play,
        Plus,
        RefreshCcw,
        RefreshCw,
        Rocket,
        Route,
        Save,
        SearchCheck,
        SlidersHorizontal,
        Sparkles,
        Timer,
        Trash2,
        TrendingUp,
        TriangleAlert,
        Wrench,
        X,
      }),
    },
  ],
  templateUrl: './roadmap-page.component.html',
  styleUrls: ['./roadmap-page.component.scss', './roadmap-detail.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RoadmapPageComponent implements OnInit, HasPendingChanges {
  readonly roadmapService = inject(RoadmapService);
  readonly formatSessionTime = formatSessionTime;
  readonly formatHours = (minutes: number): string =>
    `${(minutes / 60).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} giờ`;
  readonly availabilityService = inject(AvailabilityService);
  readonly proveModeService = inject(ProveModeService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly appToast = inject(AppToastService);
  private readonly appConfirm = inject(AppConfirmService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });

  readonly Number = Number;

  readonly lifecycleDialogs = viewChild.required(RoadmapLifecycleDialogsComponent);
  /** Actionable deadline overrun from the latest pause/resume (UC-22); null when none. */
  readonly dominoOverrun = signal<DominoDeadlineOverrun | null>(null);

  // Prove Mode Dialog State (UC-20 / FR-REPORT-003)
  readonly proveDialogOpen = signal<boolean>(false);
  readonly proveMilestoneId = signal<string | null>(null);
  readonly proveMilestoneTitle = signal<string>('');

  // Local Form Signals for Creating a New Goal & Roadmap
  readonly showCreateForm = signal<boolean>(false);
  readonly showOnboardingModal = signal<boolean>(false);
  readonly newGoalTitle = signal<string>('');
  readonly createTitleError = signal<string | null>(null);
  readonly newGoalDescription = signal<string>('');
  readonly newPriorKnowledgeLevel = signal<PriorKnowledgeLevel>('BEGINNER');
  readonly newStartDate = signal<string>('');
  readonly newTargetDate = signal<string>('');
  readonly collapsedOfficialPhases = signal<Record<string, boolean>>({});
  readonly detailRouteId = signal<string | null>(null);
  private readonly requestedScheduleView = signal<'official' | 'draft' | undefined>(undefined);
  readonly managementDialogOpen = signal<boolean>(false);
  readonly detailDialogVisible = signal<boolean>(false);
  readonly activeDetailTarget = signal<RoadmapTreeDetailTarget>(null);
  readonly planningTabs: ReadonlyArray<{ step: PlanningStep; label: string }> = [
    { step: 1, label: 'Mục tiêu' },
    { step: 2, label: 'Cột mốc' },
    { step: 3, label: 'Nhiệm vụ' },
    { step: 4, label: 'Lịch học' },
  ];

  // AI Diagnostic Clarification Questionnaire State
  readonly userAnswers = signal<Record<string, string>>({});

  readonly knowledgeLevels: Array<{ value: PriorKnowledgeLevel; label: string; desc: string }> = [
    { value: 'BEGINNER', label: 'Mới bắt đầu', desc: 'Chưa có kiến thức nền tảng, cần đi từ số 0' },
    { value: 'INTERMEDIATE', label: 'Đã có nền tảng', desc: 'Đã nắm cơ bản, muốn thực hành & áp dụng' },
    { value: 'ADVANCED', label: 'Nâng cao chuyên sâu', desc: 'Đã có kinh nghiệm, tập trung tối ưu & chuyên sâu' },
  ];

  readonly selectedDetail = computed(() => this.roadmapService.selectedRoadmapDetail());
  readonly contextSummary = computed(() => presentClarification(
    this.roadmapService.clarificationContext() ?? this.selectedDetail()?.goal?.clarification_context
  ));
  readonly detailIsReady = computed(() => this.selectedDetail()?.id === this.detailRouteId());
  readonly isDetailReadOnly = computed(() => {
    const status = this.selectedDetail()?.status;
    return status === 'COMPLETED' || status === 'ARCHIVED';
  });
  readonly canProveMilestones = computed(() => this.selectedDetail()?.status !== 'ARCHIVED');
  readonly selectedTreeNodeId = computed<string | null>(() => {
    if (!this.detailDialogVisible()) {
      return null;
    }
    const target = this.activeDetailTarget();
    if (!target) {
      return null;
    }
    return target.kind === 'milestone' ? target.id : target.taskId;
  });
  readonly officialTreeMilestones = computed<RoadmapTreeMilestoneNode[]>(() => {
    const milestones = this.roadmapService.milestones();
    const scheduledTasks = this.selectedDetail()?.scheduled_tasks ?? [];
    const proofs = this.proveModeService.proofByMilestone();
    const proveByMilestoneId: Record<string, RoadmapTreeProveSummary> = {};
    for (const [milestoneId, proof] of Object.entries(proofs)) {
      proveByMilestoneId[milestoneId] = {
        status: proof.status,
        score: proof.score,
      };
    }
    return buildOfficialTreeMilestones(milestones, scheduledTasks, proveByMilestoneId);
  });
  readonly completedMilestonesCount = computed(
    () => this.roadmapService.milestones().filter((m) => m.status === 'COMPLETED').length,
  );
  readonly completedTasksCount = computed(
    () => (this.selectedDetail()?.scheduled_tasks ?? []).filter((t) => t.status === 'COMPLETED').length,
  );
  readonly isSseActive = computed(() => {
    const sse = this.roadmapService.sseProgress();
    return (
      sse.isStreaming ||
      sse.stage === 'VALIDATING_TIER_1_2_3' ||
      sse.stage === 'RESERVED'
    );
  });
  readonly hasOfficialSchedule = computed(() => {
    const detail = this.selectedDetail();
    return Boolean(detail?.official_schedule || detail?.status === 'ACTIVE' || detail?.scheduled_tasks?.length);
  });
  readonly hasScheduleDraft = computed(() => !this.roadmapService.isReadOnlyRoadmap() &&
    Boolean(this.roadmapService.currentProposal() || this.roadmapService.editableTasks().length));
  readonly scheduleView = linkedSignal<'official' | 'draft'>(() => {
    if (!this.hasOfficialSchedule()) return 'draft';
    if (!this.hasScheduleDraft() || this.requestedScheduleView() === 'official') return 'official';
    return 'draft';
  });

  private readonly reviewRequested = signal(false);
  readonly reviewingRecovery = computed(() =>
    !!this.detailRouteId() && this.reviewRequested() &&
    this.roadmapService.activeStep() === 4 && this.scheduleView() === 'draft' &&
    this.reviewTitle() !== null
  );
  /** Drafts that move an existing schedule get a focused review; `null` for full plans. */
  readonly reviewTitle = computed(() => {
    const changes = this.roadmapService.diffSummary().schedule_changes;
    if (changes?.reset) return 'Xem lại kế hoạch học lại';
    if (changes?.whatIf) return 'Kết quả thử nhịp học';
    return changes?.recovery ? 'Xem lại lịch học bù' : null;
  });

  readonly whatIfDialogOpen = signal(false);
  readonly resetDialogOpen = signal(false);
  readonly canReset = computed(() => {
    const detail = this.selectedDetail();
    return !!this.detailRouteId() && detail?.status === 'ACTIVE' && detail.is_dormant;
  });

  readonly totalOfficialMinutes = computed<number>(() => {
    const tasks = this.selectedDetail()?.scheduled_tasks ?? [];
    return tasks.reduce((acc, t) => acc + (t.estimated_minutes || 0), 0);
  });

  readonly hasOfficialPhases = computed<boolean>(() =>
    this.roadmapService
      .officialTasksGroupedByMilestone()
      .some((group) => Boolean(group.milestone.phase_name?.trim()))
  );

  readonly officialDisplayGroups = computed<OfficialDisplayPhaseGroup[]>(() => {
    const groups = this.roadmapService.officialTasksGroupedByMilestone();
    if (groups.length === 0) {
      return [];
    }

    if (!this.hasOfficialPhases()) {
      const totalTasks = groups.reduce((acc, g) => acc + g.tasks.length, 0);
      const totalMinutes = groups.reduce(
        (acc, g) =>
          acc +
          (g.tasks.length > 0
            ? g.tasks.reduce((sum, t) => sum + (t.estimated_minutes || 0), 0)
            : g.milestone.estimated_effort_minutes || 0),
        0
      );
      return [
        {
          key: 'flat',
          showPhaseHeader: false,
          phaseOrder: 1,
          phaseName: '',
          milestones: groups,
          totalTasks,
          totalMinutes,
        },
      ];
    }

    const phaseMap = new Map<
      string,
      {
        phaseOrder: number;
        phaseName: string;
        milestones: OfficialMilestoneTaskGroup[];
      }
    >();
    let fallbackOrder = 1;

    for (const group of groups) {
      const rawName = group.milestone.phase_name?.trim() || 'Các cột mốc khác';
      const order =
        typeof group.milestone.phase_order === 'number' && group.milestone.phase_order >= 1
          ? group.milestone.phase_order
          : fallbackOrder;
      if (group.milestone.phase_name?.trim()) {
        fallbackOrder = Math.max(fallbackOrder, order + 1);
      }
      const key = `${order}::${rawName.toLowerCase()}`;
      const existing = phaseMap.get(key);
      if (existing) {
        existing.milestones.push(group);
      } else {
        phaseMap.set(key, {
          phaseOrder: order,
          phaseName: rawName,
          milestones: [group],
        });
      }
    }

    return Array.from(phaseMap.entries())
      .map(([key, bucket]) => {
        const totalTasks = bucket.milestones.reduce((acc, g) => acc + g.tasks.length, 0);
        const totalMinutes = bucket.milestones.reduce(
          (acc, g) =>
            acc +
            (g.tasks.length > 0
              ? g.tasks.reduce((sum, t) => sum + (t.estimated_minutes || 0), 0)
              : g.milestone.estimated_effort_minutes || 0),
          0
        );
        return {
          key,
          showPhaseHeader: true,
          phaseOrder: bucket.phaseOrder,
          phaseName: bucket.phaseName,
          milestones: bucket.milestones,
          totalTasks,
          totalMinutes,
        };
      })
      .sort((a, b) => a.phaseOrder - b.phaseOrder);
  });

  readonly officialMilestones = computed(() =>
    this.officialDisplayGroups().flatMap(phase => phase.milestones)
  );
  readonly officialMilestoneId = linkedSignal({
    source: () => ({ roadmapId: this.selectedDetail()?.id, groups: this.officialMilestones() }),
    computation: ({ roadmapId, groups }, previous): string => {
      if (previous?.source.roadmapId === roadmapId && groups.some(group => group.milestone.id === previous?.value)) {
        return previous?.value ?? '';
      }
      const next = groups.find(group => group.tasks.some(task =>
        task.status !== 'COMPLETED' && task.status !== 'CANCELLED' && task.status !== 'SKIPPED'
      ));
      return next?.milestone.id ?? groups[0]?.milestone.id ?? '';
    },
  });
  readonly selectedOfficialMilestone = computed(() =>
    this.officialMilestones().find(group => group.milestone.id === this.officialMilestoneId())
  );
  readonly officialPageSize = 10;
  readonly officialPageCount = computed(() =>
    Math.max(1, Math.ceil((this.selectedOfficialMilestone()?.tasks.length ?? 0) / this.officialPageSize))
  );
  readonly officialPage = linkedSignal({
    source: () => ({
      roadmapId: this.selectedDetail()?.id,
      milestoneId: this.officialMilestoneId(),
      pageCount: this.officialPageCount(),
    }),
    computation: (source, previous): number => previous
      && previous.source.roadmapId === source.roadmapId
      && previous.source.milestoneId === source.milestoneId
      ? Math.min(previous.value, source.pageCount - 1)
      : 0,
  });
  readonly officialPageTasks = computed(() => {
    const offset = this.officialPage() * this.officialPageSize;
    return this.selectedOfficialMilestone()?.tasks.slice(offset, offset + this.officialPageSize) ?? [];
  });

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.roadmapService.closeActiveStream();
    });
  }

  hasPendingChanges(): boolean {
    return this.roadmapService.proposalDirty();
  }

  getPendingChangesHeader(): string {
    return 'Rời khỏi kế hoạch chưa lưu?';
  }

  getPendingChangesMessage(): string {
    return 'Bạn có chỉnh sửa lịch học hoặc danh sách nhiệm vụ chưa lưu trong bản nháp. Nếu rời trang ngay bây giờ, các thay đổi này sẽ bị mất.';
  }

  ngOnInit(): void {
    this.availabilityService.loadMyAvailability();

    const routeId = this.route.snapshot.paramMap.get('id');
    if (!routeId || routeId === 'new') {
      this.roadmapService.loadRoadmaps();
    }

    const autoOpen = this.route.snapshot.queryParamMap.get('autoOpen');
    if (this.route.snapshot.routeConfig?.path === 'new' || routeId === 'new' || autoOpen === 'true') {
      this.availabilityService.checkPrerequisites((ready) => {
        if (!ready) {
          this.showOnboardingModal.set(true);
        } else {
          this.showCreateForm.set(true);
          this.roadmapService.setActiveStep(1);
        }
      });

      if (autoOpen === 'true') {
        const queryParams = { ...this.route.snapshot.queryParams };
        delete queryParams['autoOpen'];
        this.router.navigate([], {
          relativeTo: this.route,
          queryParams,
          replaceUrl: true,
        });
      }
    }

    // 2. Check Query Param (?goal=...)
    const queryGoal = this.route.snapshot.queryParamMap.get('goal');
    if (queryGoal) {
      this.newGoalTitle.set(queryGoal);
      const lower = queryGoal.toLowerCase();
      const now = new Date();
      if (lower.includes('fastapi')) {
        this.newPriorKnowledgeLevel.set('INTERMEDIATE');
        const targetDate = new Date(now.getTime() + 12 * 7 * 24 * 60 * 60 * 1000);
        this.newTargetDate.set(targetDate.toISOString().split('T')[0]);
      } else if (lower.includes('aws')) {
        this.newPriorKnowledgeLevel.set('BEGINNER');
        const targetDate = new Date(now.getTime() + 8 * 7 * 24 * 60 * 60 * 1000);
        this.newTargetDate.set(targetDate.toISOString().split('T')[0]);
      } else if (lower.includes('ielts')) {
        this.newPriorKnowledgeLevel.set('INTERMEDIATE');
        const targetDate = new Date(now.getTime() + 10 * 7 * 24 * 60 * 60 * 1000);
        this.newTargetDate.set(targetDate.toISOString().split('T')[0]);
      }
      if (!this.newStartDate()) {
        this.newStartDate.set(now.toISOString().split('T')[0]);
      }
      this.showCreateForm.set(true);
      this.roadmapService.setActiveStep(1);
    }

    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(params => {
      const id = params.get('id');
      if (id && id !== 'new') {
        if (this.detailRouteId() && this.detailRouteId() !== id) {
          this.roadmapService.closeActiveStream();
          this.userAnswers.set({});
          this.detailDialogVisible.set(false);
          this.activeDetailTarget.set(null);
          this.dominoOverrun.set(null);
        }
        this.detailRouteId.set(id);
        const view = this.route.snapshot.queryParamMap.get('view');
        this.requestedScheduleView.set(view === 'official' || view === 'draft' ? view : undefined);
        if (view === 'draft') {
          this.openManagementDialog(4, 'draft');
        } else if (this.detailIsReady() && view === 'official' && this.hasOfficialSchedule()) {
          this.roadmapService.setActiveStep(4);
          this.scheduleView.set('official');
        }
        this.loadDetailPage();
      }
    });
  }

  loadDetailPage(): void {
    const id = this.detailRouteId();
    if (id) {
      this.roadmapService.loadRoadmapDetail(id, this.requestedScheduleView());
    }
  }

  onLifecycleCompleted(overrun: DominoDeadlineOverrun | null): void {
    this.dominoOverrun.set(overrun);
    // Reloading replaces the draft, so keep unsaved proposal edits on screen.
    if (!this.hasPendingChanges()) {
      this.loadDetailPage();
    }
  }

  /** Opens the Schedule adaptation drawer where the learner creates a re-optimized DRAFT. */
  onReoptimizeAfterOverrun(roadmapId: string): void {
    this.dominoOverrun.set(null);
    void this.router.navigate(['/schedule'], { queryParams: { adapt: roadmapId } });
  }

  openManagementDialog(step?: PlanningStep, view?: 'official' | 'draft'): void {
    this.reviewRequested.set(view === 'draft');
    if (step) {
      this.roadmapService.setActiveStep(step);
    }
    if (view) {
      this.scheduleView.set(view);
    }
    this.managementDialogOpen.set(true);
  }

  onCanvasMilestoneClick(node: RoadmapTreeMilestoneNode): void {
    this.officialMilestoneId.set(node.id);
    this.activeDetailTarget.set({ kind: 'milestone', id: node.id });
    this.detailDialogVisible.set(true);
  }

  onCanvasTaskClick(payload: {
    milestone: RoadmapTreeMilestoneNode;
    task: RoadmapTreeTaskNode;
  }): void {
    this.officialMilestoneId.set(payload.milestone.id);
    this.activeDetailTarget.set({
      kind: 'task',
      milestoneId: payload.milestone.id,
      taskId: payload.task.id,
    });
    this.detailDialogVisible.set(true);
  }

  onDialogOpenProveMode(payload: { milestoneId: string; title: string }): void {
    this.detailDialogVisible.set(false);
    this.openProveMode(payload.milestoneId, payload.title);
  }

  onPlanningTabKey(event: KeyboardEvent, step: PlanningStep): void {
    const count = this.planningTabs.length;
    let index: number;
    switch (event.key) {
      case 'ArrowLeft': index = (step + count - 2) % count; break;
      case 'ArrowRight': index = step % count; break;
      case 'Home': index = 0; break;
      case 'End': index = count - 1; break;
      default: return;
    }
    event.preventDefault();
    const target = this.planningTabs[index].step;
    this.roadmapService.setActiveStep(target);
    const currentTab = event.currentTarget as HTMLButtonElement;
    currentTab.parentElement?.querySelector<HTMLButtonElement>(`#roadmap-tab-${target}`)?.focus();
  }

  changeOfficialPage(direction: -1 | 1): void {
    this.officialPage.update(page => Math.max(0, Math.min(page + direction, this.officialPageCount() - 1)));
  }

  toggleCreateForm(): void {
    this.createTitleError.set(null);
    if (this.showCreateForm()) {
      this.showCreateForm.set(false);
      return;
    }

    this.availabilityService.checkPrerequisites((ready) => {
      if (!ready) {
        this.showOnboardingModal.set(true);
      } else {
        this.showCreateForm.set(true);
      }
    });
  }

  closeOnboardingModal(): void {
    this.showOnboardingModal.set(false);
  }

  onConnectGoogleCalendar(): void {
    this.availabilityService.setCalendarIntegrationMode('CONNECTED');
    this.availabilityService.saveMyAvailability((res) => {
      if (res) {
        this.roadmapService.successMessage.set('Đã liên kết Google Calendar thành công!');
        this.showOnboardingModal.set(false);
        this.showCreateForm.set(true);
      }
    });
  }

  onSelectPreset(presetId: 'BUSY_PRO' | 'UNI_STUDENT' | 'BOOTCAMPER'): void {
    this.availabilityService.applyPreset(presetId);
    this.availabilityService.saveMyAvailability((res) => {
      if (res) {
        this.roadmapService.successMessage.set('Đã áp dụng mẫu quỹ giờ rảnh thành công!');
        this.showOnboardingModal.set(false);
        this.showCreateForm.set(true);
      }
    });
  }

  onNewGoalTitleChange(value: string): void {
    this.newGoalTitle.set(value);
    if (value.trim()) {
      this.createTitleError.set(null);
    }
  }

  async onSelectRoadmap(event: Event): Promise<void> {
    const select = event.target as HTMLSelectElement;
    const id = select.value;
    if (id) {
      if (this.detailRouteId()) {
        select.value = this.selectedDetail()?.id ?? '';
        if (!this.hasPendingChanges() || await this.appConfirm.confirmDiscardUnsaved(this.getPendingChangesMessage())) {
          this.openRoadmapDetail(id);
        }
      } else {
        this.roadmapService.loadRoadmapDetail(id);
      }
    }
  }

  private openRoadmapDetail(id: string): void {
    void this.router.navigate(['/roadmaps', id], { queryParams: { view: 'official' } });
  }

  onCreateRoadmap(): void {
    const title = this.newGoalTitle().trim();
    if (!title) {
      this.createTitleError.set(
        'Vui lòng nhập tiêu đề mục tiêu học tập trước khi tạo lộ trình.'
      );
      return;
    }
    this.createTitleError.set(null);
    if (!this.availabilityService.hasConfiguredAvailability()) {
      this.showOnboardingModal.set(true);
      return;
    }
    this.roadmapService.createRoadmap({
      title,
      description: this.newGoalDescription().trim() || null,
      goal_title: title,
      goal_description: this.newGoalDescription().trim() || null,
      prior_knowledge_level: this.newPriorKnowledgeLevel(),
      start_date: this.newStartDate() || null,
      target_date: this.newTargetDate() || null,
    });
    this.newGoalTitle.set('');
    this.newGoalDescription.set('');
    this.newPriorKnowledgeLevel.set('BEGINNER');
    this.userAnswers.set({});
    this.showCreateForm.set(false);
  }

  onSelectOption(questionId: string, option: string): void {
    this.userAnswers.update(curr => ({ ...curr, [questionId]: option }));
  }

  onAnswerTextChange(questionId: string, text: string): void {
    this.userAnswers.update(curr => ({ ...curr, [questionId]: text }));
  }

  onSubmitClarification(goalId: string): void {
    const questions = this.roadmapService.clarificationQuestions();
    const map = this.userAnswers();
    const answers: ClarificationAnswerItem[] = questions
      .map(q => ({
        question_id: q.question_id,
        question_text: q.text,
        answer: (map[q.question_id] || '').trim(),
      }))
      .filter(answer => answer.answer.length > 0);
    this.roadmapService.submitClarificationAnswers(goalId, answers);
  }

  onSkipClarification(): void {
    const goalId = this.selectedDetail()?.goal_id;
    this.roadmapService.skipClarification(goalId);
  }

  onTriggerClarification(goalId: string): void {
    this.roadmapService.generateClarificationQuestions(goalId);
  }

  onSaveAndValidateDraft(roadmapId: string): void {
    const prop = this.roadmapService.currentProposal();
    if (prop) {
      this.roadmapService.updateProposal(roadmapId, prop.id);
    } else {
      this.roadmapService.saveManualPlan(roadmapId);
    }
  }

  onToggleSoftOverflow(event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.roadmapService.setConfirmSoftOverflow(checked);
  }

  onToggleConfirmWarnings(event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.roadmapService.setConfirmWarnings(checked);
  }

  onToggleConfirmPartialSchedule(event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.roadmapService.setConfirmPartialSchedule(checked);
  }

  /** Show the draft that was just created, with its changes on screen. */
  reviewNewDraft(roadmapId: string): void {
    this.requestedScheduleView.set('draft');
    this.roadmapService.loadRoadmapDetail(roadmapId, 'draft');
    this.openManagementDialog(4, 'draft');
  }

  onStartReset(roadmapId: string, payload: ResetRitualRequest): void {
    this.requestedScheduleView.set('draft');
    this.roadmapService.startResetRitual(roadmapId, payload, () =>
      this.openManagementDialog(4, 'draft')
    );
  }

  onRetryFailedAi(): void {
    const stage = this.roadmapService.lastFailedStage();
    const roadmapId = this.selectedDetail()?.id;
    if (!stage) {
      return;
    }
    if (this.roadmapService.isResetJob()) {
      this.resetDialogOpen.set(true);
      return;
    }
    if (this.roadmapService.isRecoveryJob()) {
      // Generating a new plan here would replace the learner's roadmap; go back to the reschedule dialog.
      void this.router.navigate(['/schedule'], { queryParams: { adapt: 'true' } });
      return;
    }
    if (!roadmapId) {
      this.roadmapService.retryFailedAiGeneration();
      return;
    }
    if (stage === 'MILESTONES') {
      const params = this.roadmapService.lastMilestoneGenerationParams();
      if (params && (params.additionalContext || params.generationStrategy !== 'FULL_SCOPE')) {
        this.roadmapService.generateMilestonesWithAi(
          roadmapId,
          params.additionalContext,
          params.generationStrategy
        );
      } else {
        this.roadmapService.generateMilestonesWithAi(roadmapId);
      }
      return;
    }
    this.roadmapService.generateScheduleProposalWithAi(roadmapId);
  }

  getTaskGlobalIndex(task: ProposedTaskItemSchema): number {
    return this.roadmapService.editableTasks().indexOf(task);
  }

  onAddTaskToMilestone(milestoneId?: string | null, sequenceOrder?: number): void {
    const defaultDate = this.selectedDetail()?.start_date ?? null;
    this.roadmapService.addEditableTask({
      milestone_id: milestoneId ?? null,
      milestone_sequence_order: sequenceOrder ?? 1,
      title: `Nhiệm vụ mới chặng #${sequenceOrder ?? 1}`,
      task_type: 'PRACTICE',
      estimated_minutes: 60,
      scheduled_date: defaultDate,
      scheduled_start: '19:30',
      scheduled_end: '20:30',
      learning_objective: 'Nắm vững kiến thức trọng tâm và thực hành ứng dụng',
      completion_criteria: 'Hoàn thành bài tập mẫu và giải thích được nguyên lý',
      learning_resources: [],
    });
  }

  onConfirmTasksToStep4(roadmapId: string): void {
    this.scheduleView.set('draft');
    this.roadmapService.setActiveStep(4);
    const prop = this.roadmapService.currentProposal();
    if (prop && this.roadmapService.proposalDirty()) {
      this.roadmapService.updateProposal(roadmapId, prop.id);
    }
  }

  isOfficialPhaseCollapsed(key: string): boolean {
    return Boolean(this.collapsedOfficialPhases()[key]);
  }

  toggleOfficialPhase(key: string): void {
    this.collapsedOfficialPhases.update((curr) => ({
      ...curr,
      [key]: !curr[key],
    }));
  }

  hasOfficialTaskResources(resources: unknown): boolean {
    return normalizeTaskResources(resources).length > 0;
  }

  onAddTaskResource(taskGlobalIndex: number, resource: LearningResourcePayload): void {
    this.roadmapService.addResourceToTask(taskGlobalIndex, resource);
    this.appToast.success('Đã thêm tài liệu học tập', `Đã gắn "${resource.title}" vào nhiệm vụ.`);
  }

  onTaskResourcesChange(taskGlobalIndex: number, resources: LearningResourcePayload[]): void {
    this.roadmapService.setTaskResources(taskGlobalIndex, resources);
  }

  getBlockTaskTitle(taskId: string): string {
    return this.roadmapService.editableTasks().find(task => task.task_id === taskId)?.title ?? 'Nhiệm vụ học tập';
  }

  onRemoveResource(taskGlobalIndex: number, resIndex: number): void {
    this.roadmapService.removeResourceFromTask(taskGlobalIndex, resIndex);
  }

  getTaskTypeLabel(type: string | null | undefined): string {
    switch (type) {
      case 'THEORY':
        return 'Lý thuyết';
      case 'PRACTICE':
        return 'Thực hành';
      case 'REVIEW':
        return 'Ôn tập';
      case 'PROJECT':
        return 'Dự án';
      default:
        return 'Thực hành';
    }
  }

  onArchiveRoadmap(roadmapId: string): void {
    if (this.confirmationService) {
      this.confirmationService.confirm({
        header: 'Lưu trữ lộ trình học?',
        message:
          'Lộ trình sẽ chuyển sang chế độ chỉ đọc và không nhận thêm lịch học mới. Bạn có chắc chắn muốn lưu trữ không?',
        acceptLabel: 'Lưu trữ',
        rejectLabel: 'Hủy',
        acceptButtonStyleClass: 'p-button-danger',
        rejectButtonStyleClass: 'p-button-text',
        dismissableMask: true,
        closeOnEscape: true,
        accept: () => {
          this.executeArchive(roadmapId);
        },
      });
    } else {
      this.executeArchive(roadmapId);
    }
  }

  private executeArchive(roadmapId: string): void {
    this.roadmapService.archiveRoadmap(roadmapId);
  }

  openProveMode(milestoneId: string, milestoneTitle: string): void {
    this.proveMilestoneId.set(milestoneId);
    this.proveMilestoneTitle.set(milestoneTitle);
    this.proveDialogOpen.set(true);
  }

  closeProveMode(): void {
    this.proveDialogOpen.set(false);
  }

  onApproveFitCapacity(roadmapId: string, confirmedVersion: number): void {
    this.roadmapService.approveMilestones(roadmapId, undefined, {
      confirmedScopeProposalVersion: confirmedVersion,
      acceptFitCapacity: true,
    });
  }

  onRegenerateFitCapacity(roadmapId: string): void {
    this.roadmapService.generateMilestonesWithAi(
      roadmapId,
      'Thu hẹp phạm vi theo quỹ giờ hiện tại và liệt kê rõ nội dung bị hoãn.',
      'FIT_CAPACITY'
    );
  }

  formatEffort(minutes: number | null | undefined): string {
    return formatEffortMinutes(minutes);
  }

  getStatusBadgeVariant(status: string): BadgeVariant {
    switch (status) {
      case 'ACTIVE':
      case 'COMPLETED':
        return 'success';
      case 'INITIALIZED':
        return 'default';
      case 'PAUSED':
        return 'outline';
      case 'ARCHIVED':
        return 'secondary';
      default:
        return 'secondary';
    }
  }

  getStatusLabel(status: string): string {
    switch (status) {
      case 'INITIALIZED':
        return 'Mới khởi tạo';
      case 'ACTIVE':
        return 'Đang học';
      case 'PAUSED':
        return 'Tạm dừng';
      case 'COMPLETED':
        return 'Đã hoàn thành';
      case 'ARCHIVED':
        return 'Đã lưu trữ';
      default:
        return status;
    }
  }

  getKnowledgeLevelLabel(level: string | null | undefined): string {
    switch (level) {
      case 'INTERMEDIATE':
        return 'Đã có nền tảng';
      case 'ADVANCED':
        return 'Nâng cao chuyên sâu';
      case 'BEGINNER':
      default:
        return 'Mới bắt đầu';
    }
  }

  getMilestoneStatusLabel(status: string | null | undefined): string {
    switch (status) {
      case 'APPROVED':
        return 'Đã duyệt';
      case 'IN_PROGRESS':
        return 'Đang học';
      case 'COMPLETED':
        return 'Đã hoàn thành';
      case 'PENDING':
      default:
        return 'Chờ duyệt';
    }
  }

  getScheduledTaskStatusLabel(status: string | null | undefined): string {
    switch (status) {
      case 'COMPLETED':
        return 'Đã hoàn thành';
      case 'IN_PROGRESS':
        return 'Đang học';
      case 'OVERDUE':
        return 'Quá hạn';
      case 'SKIPPED':
        return 'Đã bỏ qua';
      case 'CANCELLED':
        return 'Đã hủy';
      case 'PENDING':
      default:
        return 'Chưa học';
    }
  }

  getProofSummaryLabel(status: string | null | undefined): string {
    switch (status) {
      case 'PASSED':
        return 'Đã đạt chuẩn';
      case 'NEEDS_REVIEW':
        return 'Cần ôn thêm';
      default:
        return 'Chưa đạt';
    }
  }

  getSseStageLabel(stage: string | null | undefined): string {
    switch (stage) {
      case 'RESERVED':
        return 'Đang chuẩn bị';
      case 'STREAMING':
        return 'Đang tạo nội dung';
      case 'DECOMPOSING_MILESTONES':
        return 'Đang chia cột mốc';
      case 'VALIDATING_TIER_1_2_3':
        return 'Đang kiểm tra chất lượng';
      case 'COMPLETED':
        return 'Hoàn thành';
      case 'FAILED':
        return 'Chưa hoàn tất';
      default:
        return 'Đang xử lý';
    }
  }
}
