import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  OnInit,
  inject,
  signal,
  viewChildren,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import {
  BarChart3,
  CalendarDays,
  CalendarRange,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Compass,
  LUCIDE_ICONS,
  Layers,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '../../../shared/ui/page-header/page-header.component';
import { AnalyticsStore } from '../data/analytics.store';
import {
  AnalyticsApiError,
  AnalyticsTab,
  DueConceptReviewDTO,
  ScheduleProposalResponse,
  WeeklyReflectionFormValue,
  normalizeAnalyticsTab,
} from '../models/analytics.model';
import { parseAnalyticsApiError } from '../services/analytics.service';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import { AppToastService } from '../../../core/services/app-toast.service';
import { formatLocalDateTime } from '../../../shared/utils/date-time';
import { AnalyticsKpiStripComponent } from '../ui/analytics-kpi-strip.component';
import { AnalyticsMasteryTabComponent } from '../ui/analytics-mastery-tab.component';
import {
  AnalyticsMonthlyReviewTabComponent,
  GenerateMonthlyReviewEvent,
} from '../ui/analytics-monthly-review-tab.component';
import { AnalyticsOverviewTabComponent } from '../ui/analytics-overview-tab.component';
import { AnalyticsWeeklyReviewTabComponent } from '../ui/analytics-weekly-review-tab.component';

interface AnalyticsTabDefinition {
  readonly id: AnalyticsTab;
  readonly label: string;
  readonly icon: string;
}

@Component({
  selector: 'app-analytics-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    NgTemplateOutlet,
    LucideAngularModule,
    ErrorStateComponent,
    PageHeaderComponent,
    AnalyticsKpiStripComponent,
    AnalyticsOverviewTabComponent,
    AnalyticsMasteryTabComponent,
    AnalyticsWeeklyReviewTabComponent,
    AnalyticsMonthlyReviewTabComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        BarChart3,
        CalendarDays,
        CalendarRange,
        ChevronDown,
        ChevronLeft,
        ChevronRight,
        Compass,
        Layers,
        RefreshCw,
      }),
    },
  ],
  template: `
    <div class="mx-auto flex w-full max-w-7xl flex-col gap-5 px-4 py-5 sm:gap-6 sm:px-6 sm:py-6 lg:px-8">
      <!-- Editorial Header & Refined Controls -->
      <ff-page-header
        title="Báo cáo học tập"
        subtitle="Theo dõi thời lượng, mức độ làm chủ kiến thức và tổng kết định kỳ theo tuần, tháng."
      >
        <div ffPageHeaderActions class="flex min-w-0 items-center gap-2.5">
          <!-- Refined Roadmap Filter -->
          <div class="relative min-w-0 flex-1 sm:flex-none">
            <label for="analytics-roadmap-filter" class="sr-only">
              Lọc báo cáo theo lộ trình
            </label>
            <span
              class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 inline-flex items-center justify-center text-[var(--on-surface-variant)]"
              aria-hidden="true"
            >
              <lucide-icon name="layers" [size]="16" aria-hidden="true" />
            </span>
            <select
              id="analytics-roadmap-filter"
              data-testid="analytics-roadmap-filter"
              aria-label="Lọc báo cáo theo lộ trình"
              [value]="store.selectedRoadmapId() ?? ''"
              (change)="onRoadmapFilterEvent($event)"
              class="ff-native-select h-10 w-full truncate rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] pl-9 pr-9 text-sm font-medium text-[var(--on-surface)] transition-colors duration-150 hover:border-[var(--outline)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] sm:w-64 cursor-pointer"
            >
              <option value="" [selected]="!store.selectedRoadmapId()">Tất cả lộ trình</option>
              @for (rm of store.roadmaps(); track rm.id) {
                <option [value]="rm.id" [selected]="store.selectedRoadmapId() === rm.id">
                  {{ rm.title }}
                </option>
              }
            </select>
            <span
              class="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 inline-flex items-center justify-center text-[var(--on-surface-variant)]"
              aria-hidden="true"
            >
              <lucide-icon name="chevron-down" [size]="16" aria-hidden="true" />
            </span>
          </div>

          <button
            type="button"
            class="ff-icon-btn shrink-0 focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
            data-testid="analytics-refresh-btn"
            aria-label="Làm mới dữ liệu báo cáo"
            title="Làm mới dữ liệu"
            [disabled]="store.isRefreshing()"
            (click)="refreshAll()"
          >
            <lucide-icon
              name="refresh-cw"
              [size]="18"
              [class.animate-spin]="store.isRefreshing()"
              aria-hidden="true"
            />
          </button>
        </div>
      </ff-page-header>

      <!-- Reusable Week Navigator Template -->
      <ng-template #weekControls>
        <div
          class="inline-flex h-10 items-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-0.5"
          role="group"
          aria-label="Điều hướng khoảng tuần"
        >
          <button
            type="button"
            class="grid size-9 place-items-center rounded-md text-[var(--on-surface-variant)] transition-colors duration-150 cursor-pointer hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
            data-testid="analytics-prev-week-btn"
            aria-label="Chuyển sang tuần trước"
            (click)="store.navigateWeek(-1)"
          >
            <lucide-icon name="chevron-left" [size]="16" aria-hidden="true" />
          </button>
          <span
            class="px-2 text-center text-xs font-medium text-[var(--on-surface)] ff-tabular whitespace-nowrap"
            aria-live="polite"
          >
            {{ shortWeekRange() }}
            @if (store.weekOffset() === 0) {
              <span class="font-normal text-[var(--on-surface-variant)]"> · Tuần này</span>
            }
          </span>
          <button
            type="button"
            class="grid size-9 place-items-center rounded-md text-[var(--on-surface-variant)] transition-colors duration-150 cursor-pointer hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
            data-testid="analytics-next-week-btn"
            aria-label="Chuyển sang tuần sau"
            (click)="store.navigateWeek(1)"
          >
            <lucide-icon name="chevron-right" [size]="16" aria-hidden="true" />
          </button>
          @if (store.weekOffset() !== 0) {
            <button
              type="button"
              class="mr-1 h-8 rounded-md px-2 text-xs font-medium whitespace-nowrap text-[var(--primary)] transition-colors hover:bg-[var(--primary-soft)] cursor-pointer focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
              (click)="store.resetWeek()"
            >
              Tuần này
            </button>
          }
        </div>
      </ng-template>

      <!-- Non-blocking Summary Error Alert -->
      @if (store.summaryError(); as err) {
        <ff-error-state
          data-testid="analytics-error-banner"
          title="Không thể tải tổng quan chỉ số học tập"
          [message]="err.message"
          [code]="err.code"
          [correlationId]="err.correlationId ?? null"
          [dismissible]="true"
          [compact]="true"
          (retry)="retrySummary()"
          (dismiss)="store.clearSummaryError()"
        />
      }

      <!-- Unified 4-Column Metric Strip -->
      <app-analytics-kpi-strip
        [summary]="store.summary()"
        [loading]="store.summaryLoading()"
        [error]="store.summaryError()"
      />

      <!-- Architectural Segmented 4-Tab Strip -->
      <nav aria-label="Các phân khu báo cáo học tập">
        <div
          role="tablist"
          aria-label="Các phân khu báo cáo phân tích"
          class="grid grid-cols-2 sm:inline-flex items-center gap-1 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-1"
        >
          @for (tab of tabs; track tab.id; let idx = $index) {
            <button
              #tabButton
              type="button"
              role="tab"
              [id]="'analytics-tab-' + tab.id"
              [attr.data-testid]="'analytics-tab-' + tab.id"
              [attr.aria-selected]="store.activeTab() === tab.id"
              [attr.aria-controls]="'analytics-tabpanel-' + tab.id"
              [attr.tabindex]="store.activeTab() === tab.id ? 0 : -1"
              (click)="selectTab(tab.id)"
              (keydown)="onTabKeydown($event, idx)"
              [class]="
                store.activeTab() === tab.id
                  ? 'inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-lg bg-[var(--surface-container-lowest)] px-3.5 sm:px-4 text-[13px] sm:text-sm font-medium whitespace-nowrap text-[var(--on-surface)] shadow-[0_1px_2px_rgba(17,17,17,0.06)] ring-1 ring-[var(--outline-variant)]/60 transition-all duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--primary)]'
                  : 'inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-lg px-3.5 sm:px-4 text-[13px] sm:text-sm font-medium whitespace-nowrap text-[var(--on-surface-variant)] transition-all duration-150 cursor-pointer hover:bg-[var(--surface-container-lowest)]/60 hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--primary)]'
              "
            >
              <lucide-icon
                [name]="tab.icon"
                [size]="16"
                [style.color]="store.activeTab() === tab.id ? 'var(--primary)' : 'currentColor'"
                aria-hidden="true"
              />
              <span>{{ tab.label }}</span>

              @if (tab.id === 'mastery' && store.masteryAttentionCount() > 0) {
                <span
                  data-testid="tab-badge-mastery"
                  class="inline-flex min-w-5 items-center justify-center rounded-full px-1.5 py-0.5 text-[11px] font-semibold ff-tabular leading-none"
                  [style.background-color]="'var(--warning-soft)'"
                  [style.color]="'var(--warning)'"
                  [attr.aria-label]="store.masteryAttentionCount() + ' mục cần chú ý về năng lực'"
                >
                  {{ store.masteryAttentionCount() }}
                </span>
              }

              @if (tab.id === 'weekly' && store.weeklyReviews().length > 0) {
                <span
                  data-testid="tab-badge-weekly"
                  class="inline-flex min-w-5 items-center justify-center rounded-full bg-[var(--surface-container-high)] px-1.5 py-0.5 text-[11px] font-medium ff-tabular leading-none text-[var(--on-surface-variant)]"
                >
                  {{ store.weeklyReviews().length }}
                </span>
              }

              @if (tab.id === 'monthly' && store.monthlyReviews().length > 0) {
                <span
                  data-testid="tab-badge-monthly"
                  class="inline-flex min-w-5 items-center justify-center rounded-full bg-[var(--surface-container-high)] px-1.5 py-0.5 text-[11px] font-medium ff-tabular leading-none text-[var(--on-surface-variant)]"
                >
                  {{ store.monthlyReviews().length }}
                </span>
              }
            </button>
          }
        </div>
      </nav>

      <!-- Active Tab Panel -->
      <section>
        @switch (store.activeTab()) {
          @case ('overview') {
            <div
              role="tabpanel"
              id="analytics-tabpanel-overview"
              aria-labelledby="analytics-tab-overview"
            >
              <app-analytics-overview-tab
                [weekly]="store.weekly()"
                [dailyBreakdown]="store.dailyBreakdown()"
                [weeklyLoading]="store.weeklyLoading()"
                [weeklyError]="store.weeklyError()"
                [latestWeeklyReview]="store.latestWeeklyReview()"
                [latestMonthlyReview]="store.latestMonthlyReview()"
                [weeklyReviewsLoading]="store.reviewsLoading()"
                [monthlyReviewsLoading]="store.monthlyLoading()"
                [roadmaps]="store.roadmaps()"
                [evidenceItems]="store.evidenceItems()"
                [evidenceRoadmapId]="store.selectedRoadmapId()"
                [evidenceTotal]="store.evidenceTotal()"
                [evidenceLoading]="store.evidenceLoading()"
                [evidenceLoadingMore]="store.evidenceLoadingMore()"
                [evidenceError]="store.evidenceError()"
                [scheduleChanges]="store.recentScheduleChanges()"
                [scheduleChangesLoading]="store.scheduleChangesLoading()"
                [scheduleChangesError]="store.scheduleChangesError()"
                (retryWeekly)="retryWeekly()"
                (loadMoreEvidence)="loadMoreEvidence()"
                (retryEvidence)="retryEvidence()"
                (retryScheduleChanges)="retryScheduleChanges()"
                (openWeeklyTab)="selectTab('weekly')"
                (openMonthlyTab)="selectTab('monthly')"
              >
                <ng-container analytics-week-controls [ngTemplateOutlet]="weekControls" />
              </app-analytics-overview-tab>
            </div>
          }

          @case ('mastery') {
            <div
              role="tabpanel"
              id="analytics-tabpanel-mastery"
              aria-labelledby="analytics-tab-mastery"
            >
              <app-analytics-mastery-tab
                [conceptMasteries]="store.conceptMasteries()"
                [masteriesLoading]="store.masteriesLoading()"
                [masteriesError]="store.masteriesError()"
                [proofs]="store.proofs()"
                [proofsLoading]="store.proofsLoading()"
                [proofsError]="store.proofsError()"
                [dueReviews]="store.dueReviews()"
                [dueReviewsLoading]="store.dueReviewsLoading()"
                [dueReviewsError]="store.dueReviewsError()"
                [schedulingConceptKey]="schedulingConceptKey()"
                [scheduleReviewError]="scheduleReviewError()"
                (retryMasteries)="retryMasteries()"
                (retryProofs)="retryProofs()"
                (retryDueReviews)="retryDueReviews()"
                (dismissScheduleReviewError)="scheduleReviewError.set(null)"
                (scheduleReview)="onScheduleReview($event)"
              />
            </div>
          }

          @case ('weekly') {
            <div
              role="tabpanel"
              id="analytics-tabpanel-weekly"
              aria-labelledby="analytics-tab-weekly"
            >
              <app-analytics-weekly-review-tab
                [roadmaps]="store.roadmaps()"
                [selectedRoadmapId]="store.selectedRoadmapId()"
                [weekly]="store.weekly()"
                [summary]="store.summary()"
                [weekStart]="store.weekStart()"
                [weekEnd]="store.weekEnd()"
                [weeklyReviews]="store.weeklyReviews()"
                [selectedReview]="store.selectedReview()"
                [reviewsLoading]="store.reviewsLoading()"
                [reviewsError]="store.reviewsError()"
                [generatingReview]="store.generatingReview()"
                [generateReviewError]="store.generateReviewError()"
                [generateReviewSuccess]="store.generateReviewSuccess()"
                (generateReview)="onGenerateReview($event)"
                (selectReview)="store.selectReview($event)"
                (retryReviews)="retryReviews()"
                (dismissGenerateFeedback)="store.clearGenerateReviewFeedback()"
              >
                <ng-container analytics-week-controls [ngTemplateOutlet]="weekControls" />
              </app-analytics-weekly-review-tab>
            </div>
          }

          @case ('monthly') {
            <div
              role="tabpanel"
              id="analytics-tabpanel-monthly"
              aria-labelledby="analytics-tab-monthly"
            >
              <app-analytics-monthly-review-tab
                [roadmaps]="store.roadmaps()"
                [selectedRoadmapId]="store.selectedRoadmapId()"
                [monthlyReviews]="store.monthlyReviews()"
                [selectedReview]="store.selectedMonthlyReview()"
                [loading]="store.monthlyLoading()"
                [loadError]="store.monthlyLoadError()"
                [generating]="store.generatingMonthly()"
                [generateError]="store.monthlyError()"
                [generateSuccess]="store.monthlyGenerateSuccess()"
                (generate)="onGenerateMonthlyReview($event)"
                (selectReview)="store.selectMonthlyReview($event)"
                (retryLoad)="retryMonthlyReviews()"
                (dismissFeedback)="store.clearMonthlyFeedback()"
              />
            </div>
          }
        }
      </section>
    </div>
  `,
})
export class AnalyticsPageComponent implements OnInit {
  readonly store = inject(AnalyticsStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly appConfirm = inject(AppConfirmService);
  private readonly toast = inject(AppToastService);

  protected readonly schedulingConceptKey = signal<string | null>(null);
  protected readonly scheduleReviewError = signal<AnalyticsApiError | null>(null);
  private readonly tabButtons = viewChildren<ElementRef<HTMLButtonElement>>('tabButton');

  protected readonly tabs: readonly AnalyticsTabDefinition[] = [
    {
      id: 'overview',
      label: 'Tổng quan',
      icon: 'bar-chart-3',
    },
    {
      id: 'mastery',
      label: 'Năng lực',
      icon: 'compass',
    },
    {
      id: 'weekly',
      label: 'Đánh giá tuần',
      icon: 'calendar-days',
    },
    {
      id: 'monthly',
      label: 'Đánh giá tháng',
      icon: 'calendar-range',
    },
  ];

  ngOnInit(): void {
    this.route.queryParamMap
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((params) => {
        const rawTab = params.get('tab');
        if (rawTab) {
          this.store.setActiveTab(normalizeAnalyticsTab(rawTab));
        }
      });

    this.store.refreshAll().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected selectTab(tab: AnalyticsTab): void {
    this.store.setActiveTab(tab);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  protected refreshAll(): void {
    this.store.refreshAll(true).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected onRoadmapFilterEvent(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLSelectElement) {
      this.scheduleReviewError.set(null);
      this.store.setSelectedRoadmap(target.value || null);
    }
  }

  protected retrySummary(): void {
    this.store.loadSummary().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryWeekly(): void {
    this.store.loadWeekly().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected loadMoreEvidence(): void {
    this.store.loadEvidenceTimeline(true).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryEvidence(): void {
    this.store.loadEvidenceTimeline(false).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryScheduleChanges(): void {
    this.store.loadScheduleChanges().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryMasteries(): void {
    this.store.loadConceptMasteries().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryDueReviews(): void {
    this.store.loadDueReviews().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryMonthlyReviews(): void {
    this.store.retryMonthlyReviews().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  /**
   * Spaced review: create a deterministic 20-min REVISION draft, show the learner the slot, and
   * write it to the schedule ONLY after explicit confirmation (BUSR-02).
   */
  protected onScheduleReview(item: DueConceptReviewDTO): void {
    const roadmapId = item.roadmap_id;
    if (!roadmapId || this.schedulingConceptKey()) {
      return;
    }
    this.schedulingConceptKey.set(item.concept_key);
    this.scheduleReviewError.set(null);
    this.store
      .proposeConceptRevision(roadmapId, item.concept_key)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (proposal) => void this.confirmAndApplyReview(roadmapId, proposal),
        error: (err: unknown) => {
          this.schedulingConceptKey.set(null);
          const parsed = parseAnalyticsApiError(err, 'Không thể tạo đề xuất lịch ôn tập. Vui lòng thử lại sau.');
          this.scheduleReviewError.set(parsed);
          this.toast.error('Không thể lên lịch ôn tập', parsed.message);
        },
      });
  }

  private async confirmAndApplyReview(
    roadmapId: string,
    proposal: ScheduleProposalResponse
  ): Promise<void> {
    const block = proposal.schedule_blocks?.[0];
    const accepted = await this.appConfirm.confirm({
      header: 'Thêm buổi ôn tập ngắt quãng?',
      message: `Buổi ôn ${block?.scheduled_duration_minutes ?? 20} phút lúc ${formatLocalDateTime(
        block?.scheduled_start
      )}. Lịch chỉ thay đổi khi bạn đồng ý.`,
      acceptLabel: 'Áp dụng vào lịch',
      rejectLabel: 'Để sau',
    });
    if (!accepted) {
      this.schedulingConceptKey.set(null);
      return;
    }
    this.store
      .applyProposal(roadmapId, proposal.id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.schedulingConceptKey.set(null);
          this.scheduleReviewError.set(null);
          this.toast.success('Đã thêm buổi ôn tập vào lịch');
          this.store.loadDueReviews().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
        },
        error: (err: unknown) => {
          this.schedulingConceptKey.set(null);
          const parsed = parseAnalyticsApiError(err, 'Khung giờ không còn trống, hãy thử lại.');
          this.scheduleReviewError.set(parsed);
          this.toast.error('Không thể thêm buổi ôn tập', parsed.message);
        },
      });
  }

  protected retryProofs(): void {
    this.store.loadProofs().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryReviews(): void {
    this.store.loadWeeklyReviews().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected onGenerateReview(event: {
    roadmapId: string;
    reflection: WeeklyReflectionFormValue;
    previousActionMarks: Record<string, boolean>;
  }): void {
    this.store
      .generateWeeklyReview(event.roadmapId, event.reflection, event.previousActionMarks)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  protected onGenerateMonthlyReview(event: GenerateMonthlyReviewEvent): void {
    this.store
      .generateMonthlyReview(
        event.roadmapId,
        event.year,
        event.month,
        event.reflection,
        event.previousActionMarks ?? {}
      )
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe();
  }

  protected onTabKeydown(event: KeyboardEvent, currentIndex: number): void {
    let nextIndex = currentIndex;
    if (event.key === 'ArrowRight') {
      nextIndex = (currentIndex + 1) % this.tabs.length;
    } else if (event.key === 'ArrowLeft') {
      nextIndex = (currentIndex - 1 + this.tabs.length) % this.tabs.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = this.tabs.length - 1;
    } else {
      return;
    }

    event.preventDefault();
    const nextTab = this.tabs[nextIndex];
    this.selectTab(nextTab.id);
    const btn = this.tabButtons()[nextIndex]?.nativeElement;
    btn?.focus();
  }

  protected shortWeekRange(): string {
    const start = this.store.weekStart();
    const end = this.store.weekEnd();
    const fmt = (iso: string) => {
      const parts = iso.split('-');
      return parts.length === 3 ? `${parts[2]}/${parts[1]}` : iso;
    };
    return `${fmt(start)} – ${fmt(end)}`;
  }
}
