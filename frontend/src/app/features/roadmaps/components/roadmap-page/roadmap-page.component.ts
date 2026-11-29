import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ConfirmationService } from 'primeng/api';
import { RoadmapService } from '../../services/roadmap.service';
import { AvailabilityService } from '../../../../core/services/availability.service';
import { AppToastService } from '../../../../core/services/app-toast.service';
import { HasPendingChanges } from '../../../../core/guards/pending-changes.guard';
import { BadgeDirective, BadgeVariant } from '../../../../shared/ui/badge/badge.directive';
import { TaskResourceListComponent } from '../../../../shared/components/task-resource-list/task-resource-list.component';
import {
  LearningResourcePayload,
  normalizeTaskResources,
} from '../../../../shared/components/task-resource-list/task-resource.utils';
import {
  ClarificationAnswerItem,
  MilestoneResponse,
  PriorKnowledgeLevel,
  ProposedTaskItemSchema,
  RoadmapDetailResponse,
  formatEffortMinutes,
} from '../../models/roadmap.model';
import { FitCapacityScopePanelComponent } from '../shared/fit-capacity-scope-panel/fit-capacity-scope-panel.component';
import { ProposalTaskTreeComponent } from '../shared/proposal-task-tree/proposal-task-tree.component';
import { MilestoneLike } from '../../utils/task-tree-layout.util';
import { ProveModeService } from '../../services/prove-mode.service';
import { ProveModeDialogComponent } from '../dialogs/prove-mode-dialog/prove-mode-dialog.component';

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
    BadgeDirective,
    FitCapacityScopePanelComponent,
    ProposalTaskTreeComponent,
    ProveModeDialogComponent,
    TaskResourceListComponent,
  ],
  templateUrl: './roadmap-page.component.html',
  styleUrl: './roadmap-page.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RoadmapPageComponent implements OnInit, HasPendingChanges {
  readonly roadmapService = inject(RoadmapService);
  readonly availabilityService = inject(AvailabilityService);
  readonly proveModeService = inject(ProveModeService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly appToast = inject(AppToastService);
  private readonly confirmationService = inject(ConfirmationService, { optional: true });

  readonly Number = Number;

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

  private lastToastedSuccess: string | null = untracked(() => this.roadmapService.successMessage());
  private lastToastedError: string | null = untracked(() => this.roadmapService.errorMessage());

  // AI Diagnostic Clarification Questionnaire State (FR-GOAL-002)
  readonly userAnswers = signal<Record<string, string>>({});

  readonly knowledgeLevels: Array<{ value: PriorKnowledgeLevel; label: string; desc: string }> = [
    { value: 'BEGINNER', label: 'Mới bắt đầu', desc: 'Chưa có kiến thức nền tảng, cần đi từ số 0' },
    { value: 'INTERMEDIATE', label: 'Đã có nền tảng', desc: 'Đã nắm cơ bản, muốn thực hành & áp dụng' },
    { value: 'ADVANCED', label: 'Nâng cao chuyên sâu', desc: 'Đã có kinh nghiệm, tập trung tối ưu & chuyên sâu' },
  ];

  readonly selectedDetail = computed(() => this.roadmapService.selectedRoadmapDetail());

  readonly proposalDisplayMilestones = computed<readonly MilestoneLike[]>(() => {
    const ms = this.roadmapService.milestones();
    return ms.length > 0 ? ms : this.roadmapService.editableMilestones();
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

  constructor() {
    effect(() => {
      const msg = this.roadmapService.successMessage();
      if (!msg) {
        this.lastToastedSuccess = null;
        return;
      }
      if (msg !== this.lastToastedSuccess) {
        this.lastToastedSuccess = msg;
        this.appToast.success(msg);
      }
    });

    effect(() => {
      const msg = this.roadmapService.errorMessage();
      if (!msg) {
        this.lastToastedError = null;
        return;
      }
      if (msg !== this.lastToastedError) {
        this.lastToastedError = msg;
        this.appToast.error('Thao tác chưa thành công', msg);
      }
    });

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

    // 1. Check Route Param (:id)
    const routeId = this.route.snapshot.paramMap.get('id');
    if (routeId && routeId !== 'new') {
      this.roadmapService.loadRoadmapDetail(routeId);
    } else {
      this.roadmapService.loadRoadmaps();
    }

    const autoOpen = this.route.snapshot.queryParamMap.get('autoOpen');
    if (routeId === 'new' || autoOpen === 'true') {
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

    // React to route parameter changes if navigation happens within component
    this.route.paramMap.subscribe(params => {
      const id = params.get('id');
      if (id && id !== 'new' && id !== this.roadmapService.selectedRoadmapDetail()?.id) {
        this.roadmapService.loadRoadmapDetail(id);
      }
    });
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
        const msg = 'Đã liên kết Google Calendar thành công!';
        this.lastToastedSuccess = msg;
        this.roadmapService.successMessage.set(msg);
        this.appToast.success(
          'Đã liên kết Google Calendar',
          'Lịch rảnh và lịch bận sẽ được đồng bộ để AI xếp lịch chính xác.'
        );
        this.showOnboardingModal.set(false);
        this.showCreateForm.set(true);
      }
    });
  }

  onSelectPreset(presetId: 'BUSY_PRO' | 'UNI_STUDENT' | 'BOOTCAMPER'): void {
    this.availabilityService.applyPreset(presetId);
    this.availabilityService.saveMyAvailability((res) => {
      if (res) {
        const msg = 'Đã áp dụng mẫu quỹ giờ rảnh thành công!';
        this.lastToastedSuccess = msg;
        this.roadmapService.successMessage.set(msg);
        this.appToast.success(
          'Đã áp dụng mẫu quỹ giờ rảnh',
          'Quỹ thời gian rảnh hàng tuần đã được cập nhật.'
        );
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

  onSelectRoadmap(event: Event): void {
    const id = (event.target as HTMLSelectElement).value;
    if (id) {
      this.roadmapService.loadRoadmapDetail(id);
    }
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

  onRetryFailedAi(): void {
    const stage = this.roadmapService.lastFailedStage();
    const roadmapId = this.selectedDetail()?.id;
    if (!stage) {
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

  onProposalTreeTaskChange(event: { index: number; patch: Partial<ProposedTaskItemSchema> }): void {
    this.roadmapService.updateEditableTask(event.index, event.patch);
  }

  onProposalTreeMoveTask(event: { index: number; direction: 'UP' | 'DOWN' }): void {
    this.roadmapService.proposalDirty.set(true);
    this.roadmapService.editableTasks.update(list => {
      const targetIndex = event.direction === 'UP' ? event.index - 1 : event.index + 1;
      if (targetIndex < 0 || targetIndex >= list.length) {
        return list;
      }
      const copy = [...list];
      const temp = copy[event.index];
      copy[event.index] = copy[targetIndex];
      copy[targetIndex] = temp;
      return copy;
    });
  }

  onProposalTreeRemoveTask(index: number): void {
    this.roadmapService.removeEditableTask(index);
  }

  onProposalTreeAddTask(event: { milestoneId?: string | null; sequenceOrder?: number }): void {
    this.onAddTaskToMilestone(event.milestoneId, event.sequenceOrder);
  }

  onConfirmTasksToStep4(roadmapId: string): void {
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
        return 'Lý thuyết (THEORY)';
      case 'PRACTICE':
        return 'Thực hành (PRACTICE)';
      case 'REVIEW':
        return 'Ôn tập (REVIEW)';
      case 'PROJECT':
        return 'Dự án (PROJECT)';
      default:
        return 'Thực hành (PRACTICE)';
    }
  }

  onArchiveRoadmap(roadmapId: string): void {
    if (this.confirmationService) {
      this.confirmationService.confirm({
        header: 'Lưu trữ lộ trình học?',
        message:
          'Lộ trình sẽ chuyển sang chế độ chỉ đọc (ARCHIVED) và không nhận thêm lịch học mới. Bạn có chắc chắn muốn lưu trữ không?',
        icon: 'pi pi-exclamation-circle',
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
    this.roadmapService.archiveRoadmap(roadmapId, {
      onSuccess: () => {
        this.lastToastedSuccess = this.roadmapService.successMessage();
        this.appToast.info(
          'Đã lưu trữ lộ trình',
          'Lộ trình đã chuyển sang chế độ chỉ đọc (ARCHIVED).'
        );
      },
      onError: (detail: string) => {
        this.lastToastedError = this.roadmapService.errorMessage();
        this.appToast.error('Lưu trữ thất bại', detail);
      },
    });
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
        return 'Khởi tạo (INITIALIZED)';
      case 'ACTIVE':
        return 'Đang thực thi (ACTIVE)';
      case 'PAUSED':
        return 'Tạm dừng (PAUSED)';
      case 'COMPLETED':
        return 'Hoàn thành (COMPLETED)';
      case 'ARCHIVED':
        return 'Đã lưu trữ (ARCHIVED)';
      default:
        return status;
    }
  }
}
