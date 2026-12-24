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
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import { PageHeaderComponent } from '@shared/ui/page-header/page-header.component';
import { AnalyticsStore } from '../../data/analytics.store';
import {
  AnalyticsApiError,
  AnalyticsTab,
  DueConceptReviewDTO,
  ScheduleProposalResponse,
  WeeklyReflectionFormValue,
  normalizeAnalyticsTab,
} from '../../models/analytics.model';
import { parseAnalyticsApiError } from '../../data/analytics.service';
import { AppConfirmService } from '@core/services/app-confirm.service';
import { AppToastService } from '@core/services/app-toast.service';
import { formatLocalDateTime } from '@shared/utils/date-time';
import { AnalyticsKpiStripComponent } from '../../ui/analytics-kpi-strip/analytics-kpi-strip.component';
import { AnalyticsMasteryTabComponent } from '../../ui/analytics-mastery-tab/analytics-mastery-tab.component';
import {
  AnalyticsMonthlyReviewTabComponent,
  GenerateMonthlyReviewEvent,
} from '../../ui/analytics-monthly-review-tab/analytics-monthly-review-tab.component';
import { AnalyticsOverviewTabComponent } from '../../ui/analytics-overview-tab/analytics-overview-tab.component';
import { AnalyticsWeeklyReviewTabComponent } from '../../ui/analytics-weekly-review-tab/analytics-weekly-review-tab.component';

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
  templateUrl: './analytics-page.component.html',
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
