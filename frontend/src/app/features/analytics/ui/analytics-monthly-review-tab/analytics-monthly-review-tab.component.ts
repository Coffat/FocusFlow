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
  CalendarRange,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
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
import type {
  AnalyticsApiError,
  MonthlyReflectionFormValue,
  RoadmapResponse,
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
  formatMinutesAsHours,
  formatMonthLabel,
  formatMonthYear,
  parseActionItems,
  parseFollowup,
  readSummaryInsights,
  readSummaryNumber,
  selfReportItems,
  trendIconName,
  trendLabel,
  trendTone,
} from '../../utils/review.presenter';

interface MonthOption {
  readonly key: string;
  readonly year: number;
  readonly month: number;
  readonly label: string;
}

interface MonthlyMetricCell {
  readonly label: string;
  readonly value: string;
  readonly subtext: string;
  readonly tone?: 'default' | 'moss' | 'warn';
}

interface ReflectionDisplayItem {
  readonly key: string;
  readonly label: string;
  readonly value: string;
}

export interface GenerateMonthlyReviewEvent {
  roadmapId: string;
  year: number;
  month: number;
  reflection?: MonthlyReflectionFormValue;
  previousActionMarks?: Record<string, boolean>;
}

/**
 * Dedicated Monthly SRL Review tab: full month/year selector, optional reflection composer,
 * 8/4 reading workspace with balanced 4-cell metric strip and clearly labeled editorial sections,
 * plus selectable monthly history.
 */
@Component({
  selector: 'app-analytics-monthly-review-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CalendarRange,
        CheckCircle2,
        ChevronDown,
        ChevronLeft,
        ChevronRight,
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
  templateUrl: './analytics-monthly-review-tab.component.html',
})
export class AnalyticsMonthlyReviewTabComponent {
  readonly roadmaps = input<RoadmapResponse[]>([]);
  readonly selectedRoadmapId = input<string | null>(null);
  readonly monthlyReviews = input<WeeklyReviewResponseDTO[]>([]);
  readonly selectedReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly loading = input<boolean>(false);
  readonly loadError = input<AnalyticsApiError | null>(null);
  readonly generating = input<boolean>(false);
  readonly generateError = input<AnalyticsApiError | null>(null);
  readonly generateSuccess = input<boolean>(false);
  /** Injectable clock for tests; defaults to "now". */
  readonly today = input<Date>(new Date());

  readonly generate = output<GenerateMonthlyReviewEvent>();
  readonly selectReview = output<string>();
  readonly retryLoad = output<void>();
  readonly dismissFeedback = output<void>();

  protected readonly describeTarget = describeTarget;
  protected readonly followupLabel = followupLabel;
  protected readonly followupTone = followupTone;
  protected readonly formatMonthLabel = formatMonthLabel;
  protected readonly trendLabel = trendLabel;
  protected readonly trendIconName = trendIconName;
  protected readonly bottleneckLabel = bottleneckLabel;

  protected readonly reflectionOpen = signal<boolean>(false);
  protected readonly bestWin = signal<string>('');
  protected readonly biggestBlocker = signal<string>('');
  protected readonly nextMonthCommitment = signal<string>('');
  protected readonly previousMarks = signal<Record<string, boolean>>({});

  /** Last 12 months (index 0 = current month, index 11 = 11 months ago). */
  protected readonly monthOptions = computed<MonthOption[]>(() => {
    const base = this.today();
    const list: MonthOption[] = [];
    for (let offset = 0; offset < 12; offset++) {
      const dt = new Date(base.getFullYear(), base.getMonth() - offset, 1);
      const year = dt.getFullYear();
      const month = dt.getMonth() + 1;
      list.push({
        key: `${year}-${String(month).padStart(2, '0')}`,
        year,
        month,
        label: formatMonthYear(year, month),
      });
    }
    return list;
  });

  protected readonly selectedMonthIndex = linkedSignal<Date, number>({
    source: this.today,
    computation: () => 0,
  });

  protected readonly selectedMonthOption = computed<MonthOption>(
    () => this.monthOptions()[this.selectedMonthIndex()] ?? this.monthOptions()[0]
  );

  protected readonly selectedMonthKey = computed<string>(() => this.selectedMonthOption().key);
  protected readonly canGoPrevMonth = computed<boolean>(
    () => this.selectedMonthIndex() < this.monthOptions().length - 1
  );
  protected readonly canGoNextMonth = computed<boolean>(() => this.selectedMonthIndex() > 0);

  protected readonly targetRoadmapId = linkedSignal<string>(() => {
    const globalSelected = this.selectedRoadmapId();
    if (globalSelected) return globalSelected;
    const list = this.roadmaps();
    if (list.length === 0) return '';
    return list.find((r) => r.status === 'ACTIVE')?.id ?? list[0].id;
  });

  protected readonly hasReviewForSelectedMonth = computed<boolean>(() => {
    const opt = this.selectedMonthOption();
    const prefix = `${opt.year}-${String(opt.month).padStart(2, '0')}`;
    const rmId = this.targetRoadmapId();
    return this.monthlyReviews().some(
      (r) => r.period_start.startsWith(prefix) && (!rmId || r.roadmap_id === rmId)
    );
  });

  private readonly previousMonthlyReview = computed<WeeklyReviewResponseDTO | null>(() => {
    const opt = this.selectedMonthOption();
    const selectedPrefix = `${opt.year}-${String(opt.month).padStart(2, '0')}-01`;
    const rmId = this.targetRoadmapId();
    return (
      this.monthlyReviews().find(
        (r) => r.roadmap_id === rmId && r.period_start < selectedPrefix
      ) ?? null
    );
  });

  protected readonly selfReportItems = computed<ReviewActionItem[]>(() =>
    selfReportItems(this.previousMonthlyReview()?.action_items)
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

  protected readonly hasInsightBadges = computed(
    () =>
      Boolean(this.insights().trend) ||
      Boolean(this.insights().mainBottleneck && this.insights().mainBottleneck !== 'NONE')
  );

  /** Strictly 4 balanced metric cells — no orphan 5th tile. */
  protected readonly metrics = computed<MonthlyMetricCell[]>(() => {
    const qs = this.selectedReview()?.quantitative_summary;
    const completedMins = readSummaryNumber(qs, 'completed_minutes');
    const sessions = readSummaryNumber(qs, 'completed_sessions_count');
    const adherence = readSummaryNumber(qs, 'adherence_rate_pct');
    const doneTasks = readSummaryNumber(qs, 'completed_tasks_count');
    const plannedTasks = readSummaryNumber(qs, 'planned_tasks_count');
    const weeklyFollowup = readSummaryNumber(qs, 'weekly_followup_rate_pct');
    const weeklyCount = readSummaryNumber(qs, 'weekly_reviews_count');
    const proofsPassed = readSummaryNumber(qs, 'proofs_passed_count');
    const proofsCount = readSummaryNumber(qs, 'proofs_count');
    const profDelta = readSummaryNumber(qs, 'proficient_concepts_delta');
    const profCount = readSummaryNumber(qs, 'proficient_concepts_count');

    const hoursSub =
      sessions !== null
        ? `${sessions} phiên học`
        : completedMins !== null
          ? `${completedMins} phút`
          : 'Chưa ghi nhận';

    const adherenceSub =
      doneTasks !== null && plannedTasks !== null
        ? `${doneTasks}/${plannedTasks} nhiệm vụ`
        : 'Độ bám kế hoạch';

    const weeklySub =
      weeklyCount !== null ? `${weeklyCount} tuần đã tổng kết` : 'Tỷ lệ giữ cam kết tuần';

    const masteryValue =
      proofsCount !== null
        ? `${proofsPassed ?? 0}/${proofsCount} đạt`
        : profDelta !== null
          ? `${profDelta >= 0 ? '+' : ''}${profDelta} vững`
          : profCount !== null
            ? `${profCount} vững`
            : '—';

    const masterySub =
      profDelta !== null
        ? `${profDelta >= 0 ? '+' : ''}${profDelta} khái niệm thành thạo`
        : profCount !== null
          ? `${profCount} khái niệm thành thạo`
          : 'Kết quả kiểm chứng';

    return [
      {
        label: 'Giờ học tháng',
        value: formatMinutesAsHours(completedMins),
        subtext: hoursSub,
        tone: completedMins !== null && completedMins > 0 ? 'moss' : 'default',
      },
      {
        label: 'Tỷ lệ hoàn thành',
        value: adherence !== null ? `${formatCompactNumber(adherence)}%` : '—',
        subtext: adherenceSub,
        tone: adherence !== null && adherence >= 80 ? 'moss' : 'default',
      },
      {
        label: 'Cam kết tuần',
        value: weeklyFollowup !== null ? `${formatCompactNumber(weeklyFollowup)}%` : '—',
        subtext: weeklySub,
        tone: weeklyFollowup !== null && weeklyFollowup >= 70 ? 'moss' : 'default',
      },
      {
        label: 'Kiểm chứng & Làm chủ',
        value: masteryValue,
        subtext: masterySub,
        tone: 'default',
      },
    ];
  });

  protected readonly reflectionItems = computed<ReflectionDisplayItem[]>(() => {
    const payload = this.selectedReview()?.user_reflection_payload;
    if (!payload || typeof payload !== 'object') return [];

    const labelMap: Record<string, string> = {
      best_win: 'Thành tựu nổi bật',
      biggest_blocker: 'Trở ngại lớn nhất',
      next_month_commitment: 'Trọng tâm tháng tới',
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

  protected stepMonth(deltaIndex: number): void {
    const next = this.selectedMonthIndex() + deltaIndex;
    if (next >= 0 && next < this.monthOptions().length) {
      this.selectedMonthIndex.set(next);
    }
  }

  protected onMonthSelectChange(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLSelectElement) {
      const idx = this.monthOptions().findIndex((o) => o.key === target.value);
      if (idx >= 0) {
        this.selectedMonthIndex.set(idx);
      }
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

  protected onToggleMark(itemId: string, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.previousMarks.update((prev) => ({ ...prev, [itemId]: checked }));
  }

  protected onFormSubmit(event: Event): void {
    event.preventDefault();
    this.onGenerate();
  }

  protected onGenerate(): void {
    const roadmapId = this.targetRoadmapId();
    if (!roadmapId || this.generating()) return;
    const opt = this.selectedMonthOption();

    const reflection: MonthlyReflectionFormValue = {
      best_win: this.bestWin(),
      biggest_blocker: this.biggestBlocker(),
      next_month_commitment: this.nextMonthCommitment(),
    };
    const hasReflection =
      reflection.best_win.trim().length > 0 ||
      reflection.biggest_blocker.trim().length > 0 ||
      reflection.next_month_commitment.trim().length > 0;
    const marks = this.previousMarks();
    const hasMarks = Object.keys(marks).length > 0;

    this.generate.emit({
      roadmapId,
      year: opt.year,
      month: opt.month,
      ...(hasReflection ? { reflection } : {}),
      ...(hasMarks ? { previousActionMarks: marks } : {}),
    });
  }

  protected archiveHours(item: WeeklyReviewResponseDTO): string | null {
    const mins = readSummaryNumber(item.quantitative_summary, 'completed_minutes');
    return mins !== null ? formatMinutesAsHours(mins) : null;
  }

  protected roadmapTitleById(roadmapId: string): string | null {
    return this.roadmaps().find((r) => r.id === roadmapId)?.title ?? null;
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
