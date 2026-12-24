import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ArrowRight,
  BarChart3,
  CalendarDays,
  CalendarRange,
  ChevronDown,
  Clock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  AnalyticsDailyMetricResponse,
  AnalyticsWeeklyResponse,
  EvidenceSessionItemResponse,
  RoadmapResponse,
  ScheduleChangeLogItemResponse,
  WeeklyReviewResponseDTO,
} from '../../models/analytics.model';
import {
  formatCompactNumber,
  formatDateRange,
  formatMinutesAsHours,
  formatMonthLabel,
  readSummaryNumber,
} from '../../utils/review.presenter';

interface TimeSufficiencySegment {
  key: 'JUST_RIGHT' | 'TOO_SHORT' | 'TOO_LONG';
  label: string;
  count: number;
  pct: number;
  colorVar: string;
}

@Component({
  selector: 'app-analytics-overview-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ArrowRight,
        BarChart3,
        CalendarDays,
        CalendarRange,
        ChevronDown,
        Clock,
        RefreshCw,
      }),
    },
  ],
  templateUrl: './analytics-overview-tab.component.html',
})
export class AnalyticsOverviewTabComponent {
  readonly weekly = input<AnalyticsWeeklyResponse | null>(null);
  readonly dailyBreakdown = input<AnalyticsDailyMetricResponse[]>([]);
  readonly weeklyLoading = input<boolean>(false);
  readonly weeklyError = input<AnalyticsApiError | null>(null);

  readonly latestWeeklyReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly latestMonthlyReview = input<WeeklyReviewResponseDTO | null>(null);
  readonly weeklyReviewsLoading = input<boolean>(false);
  readonly monthlyReviewsLoading = input<boolean>(false);
  readonly roadmaps = input<RoadmapResponse[]>([]);

  readonly evidenceItems = input<EvidenceSessionItemResponse[]>([]);
  readonly evidenceRoadmapId = input<string | null>(null);
  readonly evidenceTotal = input<number>(0);
  readonly evidenceLoading = input<boolean>(false);
  readonly evidenceLoadingMore = input<boolean>(false);
  readonly evidenceError = input<AnalyticsApiError | null>(null);

  readonly scheduleChanges = input<ScheduleChangeLogItemResponse[]>([]);
  readonly scheduleChangesLoading = input<boolean>(false);
  readonly scheduleChangesError = input<AnalyticsApiError | null>(null);

  readonly retryWeekly = output<void>();
  readonly loadMoreEvidence = output<void>();
  readonly retryEvidence = output<void>();
  readonly retryScheduleChanges = output<void>();
  readonly openWeeklyTab = output<void>();
  readonly openMonthlyTab = output<void>();

  protected readonly formatDateRange = formatDateRange;
  protected readonly formatMonthLabel = formatMonthLabel;

  protected readonly hoveredDayDate = signal<string | null>(null);
  protected readonly skeletonBars = [42, 70, 35, 88, 60, 50, 28];
  protected readonly evidencePageSize = 4;
  protected readonly evidencePage = linkedSignal({
    source: this.evidenceRoadmapId,
    computation: () => 0,
  });

  protected readonly activeDayMetric = computed<AnalyticsDailyMetricResponse | null>(() => {
    const hovered = this.hoveredDayDate();
    if (!hovered) return null;
    return this.dailyBreakdown().find((d) => d.date === hovered) ?? null;
  });

  protected readonly currentEvidencePage = computed(() =>
    Math.min(
      this.evidencePage(),
      Math.floor(Math.max(0, this.evidenceItems().length - 1) / this.evidencePageSize)
    )
  );
  protected readonly evidenceStart = computed(() => this.currentEvidencePage() * this.evidencePageSize);

  protected readonly visibleEvidenceItems = computed<EvidenceSessionItemResponse[]>(() =>
    this.evidenceItems().slice(this.evidenceStart(), this.evidenceStart() + this.evidencePageSize)
  );

  protected readonly hasAnyStudiedMinutes = computed(() =>
    this.dailyBreakdown().some((m) => m.minutes_studied > 0 || m.sessions_count > 0)
  );

  protected readonly maxDailyMinutes = computed(() => {
    const rawMax = Math.max(60, ...this.dailyBreakdown().map((m) => m.minutes_studied));
    return Math.ceil(rawMax / 30) * 30;
  });

  protected readonly halfDailyMinutes = computed(() => Math.round(this.maxDailyMinutes() / 2));

  protected readonly totalWeekMinutes = computed(() =>
    this.dailyBreakdown().reduce((sum, item) => sum + item.minutes_studied, 0)
  );

  protected readonly totalWeekHoursText = computed(() =>
    formatMinutesAsHours(this.totalWeekMinutes())
  );

  protected readonly weeklySnapshotHours = computed<string | null>(() => {
    const mins = readSummaryNumber(this.latestWeeklyReview()?.quantitative_summary, 'completed_minutes');
    return mins !== null ? formatMinutesAsHours(mins) : null;
  });

  protected readonly weeklySnapshotAdherence = computed<string | null>(() => {
    const adh = readSummaryNumber(this.latestWeeklyReview()?.quantitative_summary, 'adherence_rate_pct');
    return adh !== null ? formatCompactNumber(adh) : null;
  });

  protected readonly monthlySnapshotHours = computed<string | null>(() => {
    const mins = readSummaryNumber(this.latestMonthlyReview()?.quantitative_summary, 'completed_minutes');
    return mins !== null ? formatMinutesAsHours(mins) : null;
  });

  protected readonly monthlySnapshotAdherence = computed<string | null>(() => {
    const adh = readSummaryNumber(this.latestMonthlyReview()?.quantitative_summary, 'adherence_rate_pct');
    return adh !== null ? formatCompactNumber(adh) : null;
  });

  protected readonly monthlySnapshotFollowup = computed<string | null>(() => {
    const rate = readSummaryNumber(
      this.latestMonthlyReview()?.quantitative_summary,
      'weekly_followup_rate_pct'
    );
    return rate !== null ? formatCompactNumber(rate) : null;
  });

  protected readonly chartAriaLabel = computed(() => {
    const parts = this.dailyBreakdown().map((d) => `${d.day_label}: ${d.minutes_studied} phút học`);
    return `Biểu đồ phân bổ giờ học 7 ngày, tổng ${this.totalWeekMinutes()} phút. ${parts.join(', ')}`;
  });

  protected readonly canShowMoreEvidence = computed(
    () => this.evidenceStart() + this.visibleEvidenceItems().length < this.evidenceTotal()
  );

  protected readonly checkinSummary = computed(
    () =>
      this.weekly()?.checkin_summary ?? {
        checkin_count: 0,
        avg_focus_level: null,
        avg_perceived_difficulty: null,
        time_sufficiency_counts: {},
      }
  );

  protected readonly totalSufficiencyResponses = computed(() => {
    const counts = this.checkinSummary().time_sufficiency_counts ?? {};
    return (counts['JUST_RIGHT'] ?? 0) + (counts['TOO_SHORT'] ?? 0) + (counts['TOO_LONG'] ?? 0);
  });

  protected readonly sufficiencySegments = computed<TimeSufficiencySegment[]>(() => {
    const counts = this.checkinSummary().time_sufficiency_counts ?? {};
    const total = this.totalSufficiencyResponses();
    const toPct = (val: number) => (total > 0 ? Math.round((val / total) * 100) : 0);

    const justRight = counts['JUST_RIGHT'] ?? 0;
    const tooShort = counts['TOO_SHORT'] ?? 0;
    const tooLong = counts['TOO_LONG'] ?? 0;

    return [
      {
        key: 'JUST_RIGHT',
        label: 'Đủ thời gian',
        count: justRight,
        pct: toPct(justRight),
        colorVar: 'var(--primary)',
      },
      {
        key: 'TOO_SHORT',
        label: 'Thiếu thời gian',
        count: tooShort,
        pct: toPct(tooShort),
        colorVar: 'var(--warning)',
      },
      {
        key: 'TOO_LONG',
        label: 'Dư thời gian',
        count: tooLong,
        pct: toPct(tooLong),
        colorVar: 'var(--outline)',
      },
    ];
  });

  protected readonly sufficiencyAriaLabel = computed(() => {
    const parts = this.sufficiencySegments().map((s) => `${s.label}: ${s.count} (${s.pct}%)`);
    return `Phân bố cảm nhận quỹ thời gian: ${parts.join(', ')}`;
  });

  protected barColor(metric: AnalyticsDailyMetricResponse): string {
    if (this.hoveredDayDate() === metric.date) {
      return 'var(--primary-container)';
    }
    if (metric.is_today) {
      return 'var(--primary)';
    }
    return metric.minutes_studied > 0
      ? 'color-mix(in srgb, var(--primary) 26%, var(--surface-container-high))'
      : 'var(--surface-container-high)';
  }

  protected formatBarHours(minutes: number): string {
    if (minutes < 60) return `${minutes} phút`;
    return `${formatMinutesAsHours(minutes)} (${minutes} phút)`;
  }

  protected roadmapTitleById(roadmapId: string): string | null {
    return this.roadmaps().find((r) => r.id === roadmapId)?.title ?? null;
  }

  protected onShowMoreEvidence(): void {
    const nextPage = this.currentEvidencePage() + 1;
    this.evidencePage.set(nextPage);
    if (nextPage * this.evidencePageSize >= this.evidenceItems().length) {
      this.loadMoreEvidence.emit();
    }
  }

  protected primarySessionTitle(session: EvidenceSessionItemResponse): string {
    if (session.task_titles && session.task_titles.length > 0) {
      return session.task_titles[0];
    }
    return session.roadmap_title || 'Phiên học tập trung';
  }

  protected secondarySessionSubtitle(session: EvidenceSessionItemResponse): string | null {
    const extras: string[] = [];
    if (session.task_titles && session.task_titles.length > 1) {
      extras.push(session.task_titles.slice(1).join(' · '));
    }
    if (session.roadmap_title && session.task_titles && session.task_titles.length > 0) {
      extras.push(session.roadmap_title);
    }
    return extras.length > 0 ? extras.join(' · ') : null;
  }

  protected hasNumber(val: number | null | undefined): val is number {
    return typeof val === 'number' && !Number.isNaN(val);
  }

  protected barHeightPct(minutes: number): number {
    if (minutes <= 0) return 0;
    return Math.min(100, Math.max(5, Math.round((minutes / this.maxDailyMinutes()) * 100)));
  }

  protected shortDate(isoDate: string): string {
    const parts = isoDate.split('-');
    if (parts.length === 3) {
      return `${parts[2]}/${parts[1]}`;
    }
    return isoDate;
  }

  protected shortDateTime(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
    });
  }

  protected isMvsMode(mode: string): boolean {
    return mode.toUpperCase() === 'MVS';
  }

  protected formatNullable(val: number | null | undefined): string {
    if (val == null || Number.isNaN(val)) return '—';
    return Number.isInteger(val) ? String(val) : val.toFixed(1);
  }

  protected formatSufficiencyLabel(value: string): string {
    switch (value.toUpperCase()) {
      case 'JUST_RIGHT':
        return 'Đủ thời gian';
      case 'TOO_SHORT':
        return 'Thiếu thời gian';
      case 'TOO_LONG':
        return 'Dư thời gian';
      default:
        return value;
    }
  }

  protected sufficiencyMetaColor(value: string): string {
    switch (value.toUpperCase()) {
      case 'JUST_RIGHT':
        return 'var(--primary)';
      case 'TOO_SHORT':
        return 'var(--warning)';
      default:
        return 'var(--on-surface-variant)';
    }
  }

  protected formatTriggerLabel(triggerType: string, actionType: string): string {
    const code = (triggerType || actionType || '').toUpperCase();
    switch (code) {
      case 'INITIAL_APPLY':
        return 'Áp dụng lịch';
      case 'REPLAN_MERGE':
        return 'AI Reschedule';
      case 'DOMINO_SHIFT':
        return 'Điều chỉnh lịch tự động';
      case 'ROADMAP_PAUSED':
        return 'Tạm dừng lộ trình';
      case 'MANUAL_RESCHEDULE':
        return 'Dời lịch thủ công';
      case 'MANUAL_EDIT':
        return 'Chỉnh sửa thủ công';
      case 'MILESTONE_BREAKDOWN':
        return 'Phân rã cột mốc';
      case 'OVERDUE_REVISE':
        return 'Xử lý quá hạn';
      case 'REOPTIMIZE_SCHEDULE':
        return 'Tối ưu lịch';
      default:
        return triggerType || actionType || 'Điều chỉnh lịch';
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
    });
  }
}
