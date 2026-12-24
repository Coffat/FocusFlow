import {
  ChangeDetectionStrategy,
  Component,
  WritableSignal,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  Compass,
  FileText,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Minus,
  Plus,
  RefreshCw,
  TrendingDown,
  TrendingUp,
  X,
} from 'lucide-angular';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  AnalyticsSummaryResponse,
  AnalyticsWeeklyResponse,
  RoadmapResponse,
  WeeklyReflectionFormValue,
  WeeklyReviewResponseDTO,
} from '../../models/analytics.model';
import {
  ReviewActionItem,
  ReviewFollowup,
  bottleneckLabel,
  describeTarget,
  followupLabel,
  followupTone,
  formatCompactNumber,
  formatDateRange,
  formatMinutesAsHours,
  parseActionItems,
  parseFollowup,
  readSummaryInsights,
  readSummaryNumber,
  selfReportItems,
  trendIconName,
  trendLabel,
  trendTone,
} from '../../utils/review.presenter';

interface ReflectionDisplayItem {
  key: string;
  label: string;
  value: string;
}

interface MetricCell {
  label: string;
  value: string;
  subtext: string;
  tone?: 'default' | 'moss' | 'warn';
}

@Component({
  selector: 'app-analytics-weekly-review-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CalendarDays,
        CheckCircle2,
        ChevronDown,
        Compass,
        FileText,
        Minus,
        Plus,
        RefreshCw,
        TrendingDown,
        TrendingUp,
        X,
      }),
    },
  ],
  templateUrl: './analytics-weekly-review-tab.component.html',
})
export class AnalyticsWeeklyReviewTabComponent {
  readonly roadmaps = input<RoadmapResponse[]>([]);
  readonly selectedRoadmapId = input<string | null>(null);
  readonly weekly = input<AnalyticsWeeklyResponse | null>(null);
  readonly summary = input<AnalyticsSummaryResponse | null>(null);
  readonly weekStart = input<string>('');
  readonly weekEnd = input<string>('');

  readonly weeklyReviews = input<WeeklyReviewResponseDTO[]>([]);
  readonly selectedReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly reviewsLoading = input<boolean>(false);
  readonly reviewsError = input<AnalyticsApiError | null>(null);

  readonly generatingReview = input<boolean>(false);
  readonly generateReviewError = input<AnalyticsApiError | null>(null);
  readonly generateReviewSuccess = input<boolean>(false);

  readonly generateReview = output<{
    roadmapId: string;
    reflection: WeeklyReflectionFormValue;
    previousActionMarks: Record<string, boolean>;
  }>();
  readonly selectReview = output<string>();
  readonly retryReviews = output<void>();
  readonly dismissGenerateFeedback = output<void>();

  /** Collapsible composer: auto-open when 0 reviews exist, collapsed by default when reviews exist. */
  private readonly userToggledComposer = signal<boolean | null>(null);

  protected readonly isComposerVisible = computed(() => {
    if (this.generatingReview() || Boolean(this.generateReviewError())) {
      return true;
    }
    const manual = this.userToggledComposer();
    if (manual !== null) {
      return manual;
    }
    return this.weeklyReviews().length === 0 && !this.reviewsLoading();
  });

  /** Learner's ticks for last week's non-measurable commitments. */
  protected readonly previousMarks = signal<Record<string, boolean>>({});

  protected readonly archivePageSize = 4;
  protected readonly archivePage = linkedSignal({
    source: this.selectedRoadmapId,
    computation: () => 0,
  });
  protected readonly archiveLastPage = computed(() =>
    Math.floor(Math.max(0, this.weeklyReviews().length - 1) / this.archivePageSize)
  );
  protected readonly archivePageIndex = computed(() =>
    Math.min(this.archivePage(), this.archiveLastPage())
  );
  protected readonly archiveOffset = computed(() => this.archivePageIndex() * this.archivePageSize);
  protected readonly visibleArchive = computed(() =>
    this.weeklyReviews().slice(this.archiveOffset(), this.archiveOffset() + this.archivePageSize)
  );

  // Syncs with global roadmap filter when set, otherwise defaults to first ACTIVE roadmap
  protected readonly targetRoadmapId = linkedSignal<string>(() => {
    const globalSelected = this.selectedRoadmapId();
    if (globalSelected) return globalSelected;
    const list = this.roadmaps();
    if (list.length === 0) return '';
    return list.find((r) => r.status === 'ACTIVE')?.id ?? list[0].id;
  });

  protected readonly bestWin = signal<string>('');
  protected readonly biggestBlocker = signal<string>('');
  protected readonly nextWeekCommitment = signal<string>('');

  protected readonly periodStart = computed(() => this.weekly()?.week_start ?? this.weekStart());
  protected readonly periodEnd = computed(() => this.weekly()?.week_end ?? this.weekEnd());

  /** Most recent review of the selected roadmap that ended before this period. */
  private readonly previousReview = computed<WeeklyReviewResponseDTO | null>(() => {
    const start = this.periodStart();
    const roadmapId = this.targetRoadmapId();
    return (
      this.weeklyReviews().find(
        (r) => r.roadmap_id === roadmapId && (!start || r.period_end < start)
      ) ?? null
    );
  });

  protected readonly selfReportItems = computed<ReviewActionItem[]>(() =>
    selfReportItems(this.previousReview()?.action_items)
  );
  protected readonly actionItems = computed<ReviewActionItem[]>(() =>
    parseActionItems(this.selectedReview()?.action_items)
  );
  protected readonly followup = computed<ReviewFollowup[]>(() =>
    parseFollowup(this.selectedReview()?.action_followup)
  );
  protected readonly insights = computed(() =>
    readSummaryInsights(this.selectedReview()?.quantitative_summary)
  );
  protected readonly followupRatePct = computed<number | null>(() =>
    readSummaryNumber(this.selectedReview()?.quantitative_summary, 'action_followup_rate_pct')
  );
  protected readonly hasInsightBadges = computed(
    () =>
      Boolean(this.insights().trend) ||
      Boolean(this.insights().mainBottleneck && this.insights().mainBottleneck !== 'NONE') ||
      this.followupRatePct() !== null
  );

  protected readonly metricCells = computed<MetricCell[]>(() => {
    const qs = this.selectedReview()?.quantitative_summary;
    const completedMins = readSummaryNumber(qs, 'completed_minutes');
    const plannedMins = readSummaryNumber(qs, 'planned_minutes');
    const adherence = readSummaryNumber(qs, 'adherence_rate_pct');
    const doneTasks = readSummaryNumber(qs, 'completed_tasks_count');
    const plannedTasks = readSummaryNumber(qs, 'planned_tasks_count');
    const overdue = readSummaryNumber(qs, 'overdue_tasks_count');
    const backlogOverdue = readSummaryNumber(qs, 'backlog_overdue_tasks_count');
    const sessions = readSummaryNumber(qs, 'completed_sessions_count');
    const proofs = readSummaryNumber(qs, 'proofs_count');

    const hoursSub =
      completedMins !== null && plannedMins !== null && plannedMins > 0
        ? `${completedMins} / ${plannedMins} phút`
        : completedMins !== null
          ? `${completedMins} phút học`
          : 'Chưa ghi nhận';

    const adherenceSub =
      doneTasks !== null && plannedTasks !== null
        ? `${doneTasks}/${plannedTasks} nhiệm vụ`
        : doneTasks !== null
          ? `${doneTasks} nhiệm vụ xong`
          : 'Độ bám kế hoạch';

    const sessionSub =
      backlogOverdue !== null && backlogOverdue > 0
        ? `${backlogOverdue} tồn đọng`
        : proofs !== null && proofs > 0
          ? `${proofs} bài kiểm chứng`
          : '0 tồn đọng';

    return [
      {
        label: 'Giờ học',
        value: formatMinutesAsHours(completedMins),
        subtext: hoursSub,
        tone: completedMins !== null && completedMins > 0 ? 'moss' : 'default',
      },
      {
        label: 'Hoàn thành',
        value: adherence !== null ? `${formatCompactNumber(adherence)}%` : '—',
        subtext: adherenceSub,
        tone: adherence !== null && adherence >= 80 ? 'moss' : 'default',
      },
      {
        label: 'Quá hạn trong kỳ',
        value: overdue !== null ? String(overdue) : '0',
        subtext: overdue !== null && overdue > 0 ? 'Cần ưu tiên xử lý' : 'Không quá hạn',
        tone: overdue !== null && overdue > 0 ? 'warn' : 'default',
      },
      {
        label: 'Phiên học / Tồn đọng',
        value: sessions !== null ? `${sessions} phiên` : '—',
        subtext: sessionSub,
        tone: 'default',
      },
    ];
  });

  protected readonly reflectionItems = computed<ReflectionDisplayItem[]>(() => {
    const payload = this.selectedReview()?.user_reflection_payload;
    if (!payload || typeof payload !== 'object') return [];

    const labelMap: Record<string, string> = {
      best_win: 'Điều làm tốt nhất',
      biggest_blocker: 'Trở ngại lớn nhất',
      next_week_commitment: 'Cam kết tuần tới',
    };

    const items: ReflectionDisplayItem[] = [];
    for (const [key, raw] of Object.entries(payload)) {
      if (typeof raw === 'string' && raw.trim().length > 0) {
        items.push({
          key,
          label: labelMap[key] ?? key,
          value: raw.trim(),
        });
      }
    }
    return items;
  });

  protected readonly describeTarget = describeTarget;
  protected readonly followupLabel = followupLabel;
  protected readonly followupTone = followupTone;
  protected readonly formatDateRange = formatDateRange;
  protected readonly trendLabel = trendLabel;
  protected readonly trendIconName = trendIconName;
  protected readonly bottleneckLabel = bottleneckLabel;

  protected toggleComposer(): void {
    this.userToggledComposer.set(!this.isComposerVisible());
  }

  protected openComposer(): void {
    this.userToggledComposer.set(true);
  }

  protected closeComposer(): void {
    this.userToggledComposer.set(false);
  }

  protected onToggleMark(itemId: string, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.previousMarks.update((prev) => ({ ...prev, [itemId]: checked }));
  }

  protected isCurrentPeriod(item: WeeklyReviewResponseDTO): boolean {
    return item.period_start === this.periodStart() && item.period_end === this.periodEnd();
  }

  protected archiveAdherence(item: WeeklyReviewResponseDTO): string | null {
    const adh = readSummaryNumber(item.quantitative_summary, 'adherence_rate_pct');
    return adh !== null ? formatCompactNumber(adh) : null;
  }

  protected archiveTrend(item: WeeklyReviewResponseDTO): string | null {
    return readSummaryInsights(item.quantitative_summary).trend;
  }

  protected trendPillBg(trend: string): string {
    switch (trendTone(trend)) {
      case 'up':
        return 'var(--primary-soft)';
      case 'down':
        return 'var(--warning-soft)';
      default:
        return 'var(--surface-container-low)';
    }
  }

  protected trendPillBorder(trend: string): string {
    switch (trendTone(trend)) {
      case 'up':
        return 'color-mix(in srgb, var(--primary) 30%, transparent)';
      case 'down':
        return 'color-mix(in srgb, var(--warning) 30%, transparent)';
      default:
        return 'var(--outline-variant)';
    }
  }

  protected trendPillColor(trend: string): string {
    switch (trendTone(trend)) {
      case 'up':
        return 'var(--primary)';
      case 'down':
        return 'var(--warning)';
      default:
        return 'var(--on-surface-variant)';
    }
  }

  protected onTargetRoadmapChange(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLSelectElement) {
      this.targetRoadmapId.set(target.value);
    }
  }

  protected onTextInput(targetSignal: WritableSignal<string>, event: Event): void {
    const target = event.target;
    if (target instanceof HTMLTextAreaElement) {
      targetSignal.set(target.value);
    }
  }

  protected onFormSubmit(event: Event): void {
    event.preventDefault();
    this.submitReflection();
  }

  protected submitReflection(): void {
    const roadmapId = this.targetRoadmapId();
    if (!roadmapId || this.generatingReview()) return;

    this.generateReview.emit({
      roadmapId,
      reflection: {
        best_win: this.bestWin(),
        biggest_blocker: this.biggestBlocker(),
        next_week_commitment: this.nextWeekCommitment(),
      },
      previousActionMarks: this.previousMarks(),
    });
  }

  protected roadmapTitleById(roadmapId: string): string | null {
    return this.roadmaps().find((r) => r.id === roadmapId)?.title ?? null;
  }

  protected formatDateTime(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    });
  }
}
