import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { DominoOutcomeNoticeComponent } from '../../../../shared/components/domino-outcome-notice/domino-outcome-notice.component';
import { DominoDeadlineOverrun } from '../../../../shared/components/domino-outcome-notice/domino-outcome';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';
import {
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
  PlanningStep,
  PriorKnowledgeLevel,
  RoadmapResponse,
} from '../../models/roadmap.model';
import { KpiCardComponent } from '../../../../shared/components/kpi-card/kpi-card.component';
import { RoadmapCardComponent } from '../../../../shared/components/roadmap-card/roadmap-card.component';
import { PageHeaderComponent } from '../../../../shared/ui/page-header/page-header.component';
import {
  BlueprintEmptyStateComponent,
  DEFAULT_STARTER_TEMPLATES,
  StarterTemplate,
} from '../../../../shared/components/blueprint-empty-state/blueprint-empty-state.component';
import { RoadmapWizardHostComponent } from '../dialogs/roadmap-wizard-host/roadmap-wizard-host.component';
import { RoadmapLifecycleDialogsComponent } from '../dialogs/roadmap-lifecycle-dialogs/roadmap-lifecycle-dialogs.component';
import { PrerequisiteAvailabilityDialogComponent } from '../dialogs/prerequisite-availability-dialog/prerequisite-availability-dialog.component';

export type RoadmapStatusFilter = 'ALL' | 'ACTIVE' | 'PAUSED' | 'COMPLETED';
export type ViewMode = 'grid' | 'list';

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
    RoadmapLifecycleDialogsComponent,
    PrerequisiteAvailabilityDialogComponent,
    DominoOutcomeNoticeComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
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

  readonly lifecycleDialogs = viewChild.required(RoadmapLifecycleDialogsComponent);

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
    const target = this.roadmapService.roadmaps().find(r => r.id === id);
    if (target) {
      this.lifecycleDialogs().openPause(target);
    }
  }

  onResumeRoadmap(id: string): void {
    const target = this.roadmapService.roadmaps().find(r => r.id === id && r.status === 'PAUSED');
    if (target) {
      this.lifecycleDialogs().openResume(target);
    }
  }

  onLifecycleCompleted(overrun: DominoDeadlineOverrun | null): void {
    this.dominoOverrun.set(overrun);
    this.roadmapService.loadRoadmaps();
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
