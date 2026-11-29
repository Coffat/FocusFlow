import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  OnInit,
  inject,
  viewChildren,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  ChevronLeft,
  ChevronRight,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import { AnalyticsStore } from '../data/analytics.store';
import { AnalyticsTabId, WeeklyReflectionFormValue } from '../models/analytics.model';
import { AnalyticsKpiStripComponent } from '../ui/analytics-kpi-strip.component';
import { AnalyticsMasteryTabComponent } from '../ui/analytics-mastery-tab.component';
import { AnalyticsOverviewTabComponent } from '../ui/analytics-overview-tab.component';
import { AnalyticsWeeklyReviewTabComponent } from '../ui/analytics-weekly-review-tab.component';

interface AnalyticsTabDefinition {
  id: AnalyticsTabId;
  label: string;
}

@Component({
  selector: 'app-analytics-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    LucideAngularModule,
    ErrorStateComponent,
    AnalyticsKpiStripComponent,
    AnalyticsOverviewTabComponent,
    AnalyticsMasteryTabComponent,
    AnalyticsWeeklyReviewTabComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ChevronLeft,
        ChevronRight,
        RefreshCw,
      }),
    },
  ],
  template: `
    <div class="max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6">
      <!-- Page Header & Compact Controls -->
      <header class="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div class="space-y-1 min-w-0">
          <h1
            class="font-serif text-[28px] leading-[1.2] font-normal tracking-tight text-[var(--on-surface)]"
          >
            Báo cáo học tập
          </h1>
          <p class="font-sans text-[13px] text-[var(--on-surface-variant)] leading-relaxed">
            Phân tích nhịp độ học tập, hiệu suất nhận thức và lịch sử phiên tập trung
          </p>
        </div>

        <!-- Global Filter & Week Controls -->
        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <!-- Compact Roadmap Filter -->
          <div class="w-full sm:w-auto">
            <label for="analytics-roadmap-filter" class="sr-only">
              Lọc báo cáo theo lộ trình
            </label>
            <select
              id="analytics-roadmap-filter"
              data-testid="analytics-roadmap-filter"
              aria-label="Lọc báo cáo theo lộ trình"
              [value]="store.selectedRoadmapId() ?? ''"
              (change)="onRoadmapFilterEvent($event)"
              class="w-full sm:w-48 h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-[13px] font-medium text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
            >
              <option value="" [selected]="!store.selectedRoadmapId()">Tất cả lộ trình</option>
              @for (rm of store.roadmaps(); track rm.id) {
                <option [value]="rm.id" [selected]="store.selectedRoadmapId() === rm.id">
                  {{ rm.title }}
                </option>
              }
            </select>
          </div>

          <!-- Compact Week Navigator Pill -->
          <div
            class="inline-flex items-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] h-9 px-0.5"
            role="group"
            aria-label="Điều hướng khoảng tuần"
          >
            <button
              type="button"
              class="grid h-8 w-8 place-items-center rounded-md text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
              data-testid="analytics-prev-week-btn"
              aria-label="Chuyển sang tuần trước"
              (click)="store.navigateWeek(-1)"
            >
              <lucide-icon name="chevron-left" [size]="14" aria-hidden="true"></lucide-icon>
            </button>
            <span
              class="px-2 text-center text-[12px] font-medium text-[var(--on-surface)] tabular-nums whitespace-nowrap"
              aria-live="polite"
            >
              {{ shortWeekRange() }}
              @if (store.weekOffset() === 0) {
                <span class="text-[var(--on-surface-variant)] font-normal"> · Tuần này</span>
              }
            </span>
            <button
              type="button"
              class="grid h-8 w-8 place-items-center rounded-md text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
              data-testid="analytics-next-week-btn"
              aria-label="Chuyển sang tuần sau"
              (click)="store.navigateWeek(1)"
            >
              <lucide-icon name="chevron-right" [size]="14" aria-hidden="true"></lucide-icon>
            </button>
            @if (store.weekOffset() !== 0) {
              <button
                type="button"
                class="mr-1 px-2 py-1 rounded-md text-[11px] font-medium text-[var(--primary)] hover:bg-[var(--primary-soft)] transition-colors cursor-pointer whitespace-nowrap"
                (click)="store.resetWeek()"
              >
                Tuần này
              </button>
            }
          </div>

          <!-- Refresh Icon Button -->
          <button
            type="button"
            class="grid h-9 w-9 place-items-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
            data-testid="analytics-refresh-btn"
            aria-label="Làm mới dữ liệu báo cáo"
            title="Làm mới"
            [disabled]="store.isRefreshing()"
            (click)="refreshAll()"
          >
            <lucide-icon
              name="refresh-cw"
              [size]="14"
              [class.animate-spin]="store.isRefreshing()"
              aria-hidden="true"
            ></lucide-icon>
          </button>
        </div>
      </header>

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
      ></app-analytics-kpi-strip>

      <!-- Linear-Style Underline Tab Bar -->
      <div class="border-b border-[var(--outline-variant)] overflow-x-auto no-scrollbar">
        <div
          role="tablist"
          aria-label="Các phân khu báo cáo phân tích"
          class="flex min-w-max items-center gap-6"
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
              (click)="store.setActiveTab(tab.id)"
              (keydown)="onTabKeydown($event, idx)"
              [class]="
                store.activeTab() === tab.id
                  ? 'relative -mb-px inline-flex items-center gap-1.5 border-b-2 border-[var(--primary)] pb-3 pt-1 text-[13px] font-semibold text-[var(--on-surface)] transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]'
                  : 'relative -mb-px inline-flex items-center gap-1.5 border-b-2 border-transparent pb-3 pt-1 text-[13px] font-medium text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]'
              "
            >
              <span>{{ tab.label }}</span>
              @if (tab.id === 'mastery' && store.illusionOfCompetenceCount() > 0) {
                <span
                  class="text-[12px] font-medium tabular-nums"
                  [style.color]="
                    store.activeTab() === 'mastery' ? 'var(--on-surface)' : 'var(--warning)'
                  "
                  [attr.aria-label]="
                    store.illusionOfCompetenceCount() + ' khái niệm có cảnh báo lệch tự tin'
                  "
                >
                  ({{ store.illusionOfCompetenceCount() }})
                </span>
              }
            </button>
          }
        </div>
      </div>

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
                [evidenceItems]="store.evidenceItems()"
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
              ></app-analytics-overview-tab>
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
                (retryMasteries)="retryMasteries()"
                (retryProofs)="retryProofs()"
              ></app-analytics-mastery-tab>
            </div>
          }

          @case ('review') {
            <div
              role="tabpanel"
              id="analytics-tabpanel-review"
              aria-labelledby="analytics-tab-review"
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
              ></app-analytics-weekly-review-tab>
            </div>
          }
        }
      </section>
    </div>
  `,
})
export class AnalyticsPageComponent implements OnInit {
  readonly store = inject(AnalyticsStore);
  private readonly destroyRef = inject(DestroyRef);
  private readonly tabButtons = viewChildren<ElementRef<HTMLButtonElement>>('tabButton');

  protected readonly tabs: readonly AnalyticsTabDefinition[] = [
    {
      id: 'overview',
      label: 'Tổng quan',
    },
    {
      id: 'mastery',
      label: 'Năng lực học tập',
    },
    {
      id: 'review',
      label: 'Đánh giá tuần',
    },
  ];

  ngOnInit(): void {
    this.store.refreshAll().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected refreshAll(): void {
    this.store.refreshAll(true).pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected onRoadmapFilterEvent(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLSelectElement) {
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

  protected retryProofs(): void {
    this.store.loadProofs().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected retryReviews(): void {
    this.store.loadWeeklyReviews().pipe(takeUntilDestroyed(this.destroyRef)).subscribe();
  }

  protected onGenerateReview(event: {
    roadmapId: string;
    reflection: WeeklyReflectionFormValue;
  }): void {
    this.store
      .generateWeeklyReview(event.roadmapId, event.reflection)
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
    this.store.setActiveTab(nextTab.id);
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
