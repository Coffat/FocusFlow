import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  CheckCircle2,
  Clock,
  Compass,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
} from 'lucide-angular';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  ConceptMasteryItemDTO,
  ConceptMasteryListResponseDTO,
  DueConceptReviewDTO,
  MilestoneProofSummaryDTO,
} from '../../models/analytics.model';
import { formatLocalDateTime } from '@shared/utils/date-time';

type MasteryFilter = 'all' | 'attention' | 'solid';

const LEVEL_LABELS: Record<string, string> = {
  NOVICE: 'Mới bắt đầu',
  DEVELOPING: 'Đang phát triển',
  PROFICIENT: 'Thành thạo',
  MASTERED: 'Làm chủ',
};

@Component({
  selector: 'app-analytics-mastery-tab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowRight,
        Award,
        CheckCircle2,
        Clock,
        Compass,
        RefreshCw,
      }),
    },
  ],
  templateUrl: './analytics-mastery-tab.component.html',
})
export class AnalyticsMasteryTabComponent {
  readonly conceptMasteries = input<ConceptMasteryListResponseDTO | null>(null);
  readonly masteriesLoading = input<boolean>(false);
  readonly masteriesError = input<AnalyticsApiError | null>(null);

  readonly proofs = input<MilestoneProofSummaryDTO[]>([]);
  readonly proofsLoading = input<boolean>(false);
  readonly proofsError = input<AnalyticsApiError | null>(null);

  readonly dueReviews = input<DueConceptReviewDTO[]>([]);
  readonly dueReviewsLoading = input<boolean>(false);
  readonly dueReviewsError = input<AnalyticsApiError | null>(null);
  readonly schedulingConceptKey = input<string | null>(null);
  readonly scheduleReviewError = input<AnalyticsApiError | null>(null);

  readonly scheduleReview = output<DueConceptReviewDTO>();
  readonly retryDueReviews = output<void>();
  readonly dismissScheduleReviewError = output<void>();
  readonly retryMasteries = output<void>();
  readonly retryProofs = output<void>();

  protected readonly Math = Math;
  protected readonly masteryFilter = signal<MasteryFilter>('all');

  protected readonly masteryItems = computed<ConceptMasteryItemDTO[]>(
    () => this.conceptMasteries()?.items ?? []
  );

  protected readonly attentionCount = computed<number>(
    () =>
      this.masteryItems().filter(
        (i) => i.is_illusion_of_competence || i.status === 'NEEDS_REINFORCEMENT'
      ).length
  );

  protected readonly solidCount = computed<number>(
    () => this.masteryItems().filter((i) => i.status === 'MASTERED').length
  );

  protected readonly filteredMasteryItems = computed<ConceptMasteryItemDTO[]>(() => {
    const items = this.masteryItems();
    switch (this.masteryFilter()) {
      case 'attention':
        return items.filter(
          (i) => i.is_illusion_of_competence || i.status === 'NEEDS_REINFORCEMENT'
        );
      case 'solid':
        return items.filter((i) => i.status === 'MASTERED');
      case 'all':
      default:
        return items;
    }
  });

  protected filterChipClass(active: boolean): string {
    return active
      ? 'inline-flex min-h-9 items-center gap-1.5 rounded-full bg-[var(--on-surface)] px-3.5 text-xs font-medium text-[var(--inverse-on-surface)] transition-colors duration-150 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]'
      : 'inline-flex min-h-9 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3.5 text-xs font-medium text-[var(--on-surface-variant)] transition-colors duration-150 cursor-pointer hover:border-[var(--outline)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]';
  }

  levelLabel(level: string | null | undefined): string {
    return level ? (LEVEL_LABELS[level] ?? level) : '';
  }

  formatTime(iso: string | null | undefined): string {
    return formatLocalDateTime(iso);
  }

  protected hasNumber(val: number | null | undefined): val is number {
    return typeof val === 'number' && !Number.isNaN(val);
  }

  protected clampPct(val: number): number {
    return Math.min(100, Math.max(0, Math.round(val)));
  }

  protected formatPct(val: number): string {
    return Number.isInteger(val) ? String(val) : val.toFixed(1);
  }

  protected confidencePct(score: number | null | undefined): number {
    if (!this.hasNumber(score)) return 0;
    const normalized = score <= 1 ? score * 100 : score;
    return this.clampPct(normalized);
  }

  protected formatScore(score: number | null | undefined): string {
    if (!this.hasNumber(score)) return '—';
    const normalized = score <= 1 ? score * 100 : score;
    return Number.isInteger(normalized) ? String(normalized) : normalized.toFixed(1);
  }

  protected formatSignedGap(gap: number | null | undefined): string {
    if (!this.hasNumber(gap)) return '0%';
    const rounded = Number.isInteger(gap) ? gap : Number(gap.toFixed(1));
    return rounded > 0 ? `+${rounded}%` : `${rounded}%`;
  }

  protected statusLabel(status: ConceptMasteryItemDTO['status']): string {
    switch (status) {
      case 'MASTERED':
        return 'Thành thạo';
      case 'DEVELOPING':
        return 'Đang phát triển';
      case 'NEEDS_REINFORCEMENT':
        return 'Cần củng cố';
    }
  }

  protected statusColor(status: ConceptMasteryItemDTO['status']): string {
    switch (status) {
      case 'MASTERED':
        return 'var(--primary)';
      case 'DEVELOPING':
        return 'var(--on-surface-variant)';
      case 'NEEDS_REINFORCEMENT':
        return 'var(--warning)';
    }
  }

  protected statusBg(status: ConceptMasteryItemDTO['status']): string {
    switch (status) {
      case 'MASTERED':
        return 'var(--primary-soft)';
      case 'DEVELOPING':
        return 'var(--surface-container-low)';
      case 'NEEDS_REINFORCEMENT':
        return 'var(--warning-soft)';
    }
  }

  protected isProofAttention(status: string): boolean {
    const upper = status.toUpperCase();
    return upper === 'FAILED' || upper === 'NEEDS_REVIEW';
  }

  protected proofStatusLabel(status: string): string {
    switch (status.toUpperCase()) {
      case 'PASSED':
        return 'Đạt chuẩn';
      case 'FAILED':
      case 'NEEDS_REVIEW':
        return 'Cần ôn tập';
      case 'GRADED':
        return 'Đã chấm';
      case 'IN_PROGRESS':
      case 'PENDING':
        return 'Đang chờ';
      default:
        return 'Đang xử lý';
    }
  }

  protected proofStatusColor(status: string): string {
    switch (status.toUpperCase()) {
      case 'PASSED':
        return 'var(--primary)';
      case 'FAILED':
      case 'NEEDS_REVIEW':
        return 'var(--warning)';
      default:
        return 'var(--on-surface-variant)';
    }
  }

  protected proofStatusBg(status: string): string {
    switch (status.toUpperCase()) {
      case 'PASSED':
        return 'var(--primary-soft)';
      case 'FAILED':
      case 'NEEDS_REVIEW':
        return 'var(--warning-soft)';
      default:
        return 'var(--surface-container-low)';
    }
  }

  protected proofStatusIcon(status: string): string {
    switch (status.toUpperCase()) {
      case 'PASSED':
        return 'check-circle-2';
      case 'FAILED':
      case 'NEEDS_REVIEW':
        return 'alert-triangle';
      default:
        return 'clock';
    }
  }

  protected formatDate(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    });
  }
}
