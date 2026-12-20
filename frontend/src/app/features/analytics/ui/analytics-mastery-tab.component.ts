import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ArrowRight,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  ConceptMasteryItemDTO,
  ConceptMasteryListResponseDTO,
  DueConceptReviewDTO,
  MilestoneProofSummaryDTO,
} from '../models/analytics.model';
import { formatLocalDateTime } from '../../../shared/utils/date-time';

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
  imports: [RouterLink, LucideAngularModule, ErrorStateComponent, EmptyStateComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ArrowRight,
      }),
    },
  ],
  template: `
    <div class="space-y-6">
      <!-- 0. Intelligent Revision: concepts whose spaced review is due -->
      @if (dueReviews().length > 0) {
        <section
          data-testid="due-reviews-section"
          class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden"
          aria-labelledby="due-reviews-heading"
        >
          <div class="border-b border-[var(--outline-variant)] px-4 py-4 sm:px-5">
            <h2 id="due-reviews-heading" class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
              Đến hạn ôn tập ({{ dueReviews().length }})
            </h2>
            <p class="text-[12px] text-[var(--on-surface-variant)] mt-0.5">
              Buổi ôn kéo dài 20 phút. Bạn xác nhận trước khi thêm vào lịch.
            </p>
          </div>
          <ul class="divide-y divide-[var(--outline-variant)]">
            @for (item of dueReviews(); track item.concept_key) {
              <li class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-4 py-3 sm:px-5">
                <div class="min-w-0">
                  <p class="line-clamp-2 break-words text-sm font-medium text-[var(--on-surface)]" [title]="item.concept_name || item.concept_key">
                    {{ item.concept_name || item.concept_key }}
                  </p>
                  <p class="mt-1 text-xs text-[var(--on-surface-variant)]">
                    {{ levelLabel(item.mastery_level) }} · đến hạn {{ formatTime(item.next_review_at) }}
                  </p>
                </div>
                <button
                  type="button"
                  [attr.data-testid]="'schedule-review-' + item.concept_key"
                  [disabled]="!item.roadmap_id || schedulingConceptKey() !== null"
                  (click)="scheduleReview.emit(item)"
                  class="min-h-10 rounded-lg border border-[var(--outline-variant)] px-3 text-xs font-medium whitespace-nowrap text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] focus-visible:outline-2 focus-visible:outline-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {{ schedulingConceptKey() === item.concept_key ? 'Đang tìm giờ...' : 'Lên lịch ôn' }}
                </button>
              </li>
            }
          </ul>
        </section>
      }

      <!-- 1. Skill Mastery Matrix (Single-track Dual-Indicator Rows) -->
      <section
        class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden"
        aria-labelledby="mastery-matrix-heading"
      >
        <div
          class="px-6 py-4 border-b border-[var(--outline-variant)] flex flex-wrap items-center justify-between gap-3"
        >
          <h2
            id="mastery-matrix-heading"
            class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
          >
            Mức độ làm chủ kiến thức
          </h2>

          <div
            class="flex flex-wrap items-center gap-4 text-[12px] text-[var(--on-surface-variant)]"
          >
            <span class="inline-flex items-center gap-1.5">
              <span
                class="w-3 h-[2px] rounded-full shrink-0"
                [style.background-color]="'var(--primary)'"
                aria-hidden="true"
              ></span>
              <span>Điểm kiểm tra</span>
            </span>
            <span class="inline-flex items-center gap-1.5">
              <span
                class="w-2 h-2 rounded-full shrink-0"
                [style.background-color]="'var(--intelligence)'"
                aria-hidden="true"
              ></span>
              <span>Mức tự tin</span>
            </span>

            @if (conceptMasteries(); as cm) {
              <span class="hidden sm:inline text-[var(--outline-variant)]" aria-hidden="true">
                |
              </span>
              <span class="tabular-nums">
                <span data-testid="mastery-total-count">{{ cm.total }} khái niệm</span>
                @if (cm.illusion_of_competence_count > 0) {
                  <span data-testid="mastery-illusion-summary-badge">
                    · {{ cm.illusion_of_competence_count }} lệch tự tin
                  </span>
                }
              </span>
            }
          </div>
        </div>

        <!-- Subtle Warm Notice Line when Illusion of Competence > 0 -->
        @if ((conceptMasteries()?.illusion_of_competence_count ?? 0) > 0) {
          <div
            role="status"
            data-testid="illusion-of-competence-banner"
            class="px-6 py-2.5 border-b border-[var(--outline-variant)] flex items-center gap-2.5 text-[12px] text-[var(--on-surface)]"
            [style.background-color]="'var(--warning-soft)'"
          >
            <span
              class="w-1.5 h-1.5 rounded-full shrink-0"
              [style.background-color]="'var(--warning)'"
              aria-hidden="true"
            ></span>
            <span>
              <span class="tabular-nums font-semibold">
                {{ conceptMasteries()?.illusion_of_competence_count }}
              </span>
              chủ đề có độ tự tin cao hơn kết quả thực tế. Nên ôn lại trước khi qua cột mốc mới.
            </span>
          </div>
        }

        @if (masteriesError(); as err) {
          <div class="p-5">
            <ff-error-state
              title="Không thể tải tiến độ kiến thức"
              [message]="err.message"
              [code]="err.code"
              [correlationId]="err.correlationId ?? null"
              [compact]="true"
              (retry)="retryMasteries.emit()"
            />
          </div>
        } @else if (masteriesLoading() && !conceptMasteries()) {
          <div class="divide-y divide-[var(--hairline-subtle)] animate-pulse">
            @for (slot of [0, 1, 2]; track slot) {
              <div class="px-6 py-4 grid grid-cols-1 md:grid-cols-12 items-center gap-4">
                <div class="md:col-span-4 space-y-1.5">
                  <div class="h-4 w-44 rounded bg-[var(--surface-container-high)]"></div>
                  <div class="h-3 w-24 rounded bg-[var(--surface-container-low)]"></div>
                </div>
                <div class="md:col-span-5">
                  <div class="h-1 w-full rounded bg-[var(--surface-container-high)]"></div>
                </div>
                <div class="md:col-span-3 flex justify-end">
                  <div class="h-4 w-16 rounded bg-[var(--surface-container-high)]"></div>
                </div>
              </div>
            }
          </div>
        } @else if (masteryItems().length === 0) {
          <div class="p-5">
            <ff-empty-state
              data-testid="mastery-empty"
              icon="compass"
              title="Chưa có dữ liệu về mức độ nắm vững"
              description="Khi bạn học và làm bài kiểm tra tại các cột mốc, kết quả sẽ được tổng hợp ở đây."
              actionLabel="Xem lộ trình học"
              actionRouterLink="/roadmaps"
              [compact]="true"
            />
          </div>
        } @else {
          <ul
            class="divide-y divide-[var(--hairline-subtle)]"
            aria-label="Danh sách năng lực theo từng khái niệm"
          >
            @for (item of masteryItems(); track item.id) {
              <li
                class="grid grid-cols-1 items-center gap-3 px-4 py-4 sm:px-5 md:grid-cols-12 md:gap-4"
                data-testid="concept-mastery-row"
              >
                <!-- Left: Concept Name + 6px dot + quiet status -->
                <div class="md:col-span-4 min-w-0">
                  <h3 class="break-words font-sans text-sm font-semibold text-[var(--on-surface)]">
                    {{ item.concept_name }}
                  </h3>
                  <div
                    class="mt-0.5 flex items-center gap-1.5 text-[11.5px] text-[var(--on-surface-variant)]"
                  >
                    <span
                      class="w-1.5 h-1.5 rounded-full shrink-0"
                      [style.background-color]="statusColor(item.status)"
                      aria-hidden="true"
                    ></span>
                    <span>{{ statusLabel(item.status) }}</span>
                  </div>
                </div>

                <!-- Middle: Single-track Dual-Indicator Bar (4px track + 8px royal-plum confidence marker) -->
                <div class="md:col-span-4">
                  <div
                    class="relative h-1 w-full rounded-full bg-[var(--surface-container-high)]"
                    role="progressbar"
                    [attr.aria-label]="'Năng lực ' + item.concept_name"
                    [attr.aria-valuenow]="Math.round(item.mastery_pct)"
                    aria-valuemin="0"
                    aria-valuemax="100"
                  >
                    <div
                      class="absolute inset-y-0 left-0 rounded-full transition-all duration-300"
                      [style.width.%]="clampPct(item.mastery_pct)"
                      [style.background-color]="'var(--primary)'"
                    ></div>
                    @if (hasNumber(item.confidence_score)) {
                      <span
                        class="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 w-2 h-2 rounded-full ring-2 ring-[var(--surface-container-lowest)]"
                        [style.left.%]="confidencePct(item.confidence_score)"
                        [style.background-color]="'var(--intelligence)'"
                        [attr.title]="'Mức tự tin: ' + confidencePct(item.confidence_score) + '%'"
                        aria-hidden="true"
                      ></span>
                    }
                  </div>
                </div>

                <!-- Right: Tabular Mastery % + Quiet Delta / Lệch tự tin -->
                <div
                  class="flex flex-wrap items-center gap-x-3 gap-y-1 tabular-nums md:col-span-4 md:justify-end"
                >
                  <span class="text-xs text-[var(--on-surface-variant)]">
                    Kiểm tra <strong class="font-semibold text-[var(--on-surface)]">{{ formatPct(item.mastery_pct) }}%</strong>
                  </span>
                  @if (hasNumber(item.confidence_score)) {
                    <span class="text-xs text-[var(--on-surface-variant)]">
                      Tự tin <strong class="font-semibold text-[var(--on-surface)]">{{ confidencePct(item.confidence_score) }}%</strong>
                    </span>
                  }
                  @if (item.is_illusion_of_competence) {
                    <span
                      data-testid="illusion-warning-badge"
                      class="text-[12px] font-medium"
                      [style.color]="'var(--warning)'"
                    >
                      @if (hasNumber(item.calibration_gap)) {
                        {{ formatSignedGap(item.calibration_gap) }}
                      }
                      Lệch tự tin
                    </span>
                  } @else if (hasNumber(item.calibration_gap)) {
                    <span class="text-[12px] text-[var(--on-surface-variant)]">
                      Chênh lệch {{ formatSignedGap(item.calibration_gap) }}
                    </span>
                  }
                </div>
              </li>
            }
          </ul>
        }
      </section>

      <!-- 2. Stripe-style Milestone Proof History Table -->
      <section
        class="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] overflow-hidden"
        aria-labelledby="proof-history-heading"
      >
        <div
          class="px-6 py-4 border-b border-[var(--outline-variant)] flex items-baseline justify-between gap-2"
        >
          <h2
            id="proof-history-heading"
            class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
          >
            Lịch sử kiểm chứng cột mốc
          </h2>
          <span class="text-[12px] tabular-nums text-[var(--on-surface-variant)] shrink-0">
            {{ proofs().length }} bài kiểm chứng
          </span>
        </div>

        @if (proofsError(); as err) {
          <div class="p-5">
            <ff-error-state
              title="Không thể tải kết quả kiểm tra"
              [message]="err.message"
              [code]="err.code"
              [correlationId]="err.correlationId ?? null"
              [compact]="true"
              (retry)="retryProofs.emit()"
            />
          </div>
        } @else if (proofsLoading() && proofs().length === 0) {
          <div class="p-5 space-y-3 animate-pulse">
            @for (slot of [0, 1, 2]; track slot) {
              <div class="h-11 w-full rounded bg-[var(--surface-container-low)]"></div>
            }
          </div>
        } @else if (proofs().length === 0) {
          <div class="p-5">
            <ff-empty-state
              data-testid="proofs-empty"
              icon="award"
              title="Chưa có bài kiểm tra nào"
              description="Kết quả sẽ xuất hiện sau khi bạn hoàn thành bài kiểm tra kiến thức tại một cột mốc."
              actionLabel="Xem lộ trình"
              actionRouterLink="/roadmaps"
              [compact]="true"
            />
          </div>
        } @else {
          <!-- Desktop Table (>= 768px) -->
          <div class="hidden md:block overflow-x-auto">
            <table
              class="w-full text-left border-collapse"
              aria-label="Bảng kết quả kiểm tra kiến thức theo cột mốc"
            >
              <thead>
                <tr
                  class="border-b border-[var(--outline-variant)] text-xs font-medium text-[var(--on-surface-variant)]"
                >
                  <th scope="col" class="px-6 py-3">Cột mốc</th>
                  <th scope="col" class="px-4 py-3">Trạng thái</th>
                  <th scope="col" class="px-4 py-3 text-right">Điểm</th>
                  <th scope="col" class="px-4 py-3 text-right">Độ lệch</th>
                  <th scope="col" class="px-4 py-3 text-right">Ngày chấm</th>
                  <th scope="col" class="px-6 py-3 text-right">
                    <span class="sr-only">Hành động</span>
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--hairline-subtle)] text-[13px]">
                @for (proof of proofs(); track proof.id) {
                  <tr
                    data-testid="proof-history-row"
                    class="hover:bg-[var(--surface-container-low)]/60 transition-colors"
                  >
                    <td class="px-6 py-3.5 font-medium text-[var(--on-surface)] max-w-[300px]">
                      <div class="truncate">
                        {{ proof.milestone_title || 'Cột mốc kiểm chứng' }}
                      </div>
                    </td>
                    <td class="px-4 py-3.5">
                      <span class="inline-flex items-center gap-1.5 text-[12.5px] text-[var(--on-surface)]">
                        <span
                          class="w-1.5 h-1.5 rounded-full shrink-0"
                          [style.background-color]="proofStatusColor(proof.status)"
                          aria-hidden="true"
                        ></span>
                        <span>{{ proofStatusLabel(proof.status) }}</span>
                      </span>
                    </td>
                    <td
                      class="px-4 py-3.5 text-right tabular-nums font-medium"
                      [style.color]="
                        isProofAttention(proof.status) ? 'var(--warning)' : 'var(--on-surface)'
                      "
                    >
                      @if (hasNumber(proof.verified_score)) {
                        {{ formatScore(proof.verified_score) }}%
                      } @else {
                        <span class="text-[var(--on-surface-variant)] font-normal">—</span>
                      }
                    </td>
                    <td class="px-4 py-3.5 text-right tabular-nums">
                      @if (hasNumber(proof.calibration_gap)) {
                        <span
                          [style.color]="
                            proof.is_illusion_of_competence
                              ? 'var(--warning)'
                              : 'var(--on-surface-variant)'
                          "
                        >
                          {{ formatSignedGap(proof.calibration_gap) }}
                        </span>
                      } @else {
                        <span class="text-[var(--on-surface-variant)]">—</span>
                      }
                    </td>
                    <td class="px-4 py-3.5 text-right tabular-nums text-[var(--on-surface-variant)]">
                      {{ formatDate(proof.graded_at || proof.created_at) }}
                    </td>
                    <td class="px-6 py-3.5 text-right">
                      <a
                        [routerLink]="
                          proof.roadmap_id ? ['/roadmaps', proof.roadmap_id] : ['/roadmaps']
                        "
                        class="inline-flex items-center gap-1 text-[12.5px] font-medium hover:underline"
                        [style.color]="
                          isProofAttention(proof.status) ? 'var(--warning)' : 'var(--primary)'
                        "
                        [attr.aria-label]="
                          'Đi tới lộ trình để ôn tập hoặc kiểm chứng ' +
                          (proof.milestone_title || 'cột mốc')
                        "
                      >
                        <span>{{ isProofAttention(proof.status) ? 'Ôn tập' : 'Xem chi tiết' }}</span>
                        <lucide-icon name="arrow-right" [size]="12" aria-hidden="true"></lucide-icon>
                      </a>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>

          <!-- Mobile Card View (< 768px, zero horizontal overflow) -->
          <ul class="md:hidden divide-y divide-[var(--hairline-subtle)]">
            @for (proof of proofs(); track proof.id) {
              <li class="px-5 py-4 space-y-2">
                <div class="flex items-start justify-between gap-3">
                  <span class="text-[13px] font-semibold text-[var(--on-surface)]">
                    {{ proof.milestone_title || 'Cột mốc kiểm chứng' }}
                  </span>
                  <span class="inline-flex items-center gap-1.5 text-[12px] shrink-0">
                    <span
                      class="w-1.5 h-1.5 rounded-full shrink-0"
                      [style.background-color]="proofStatusColor(proof.status)"
                      aria-hidden="true"
                    ></span>
                    <span class="text-[var(--on-surface)]">
                      {{ proofStatusLabel(proof.status) }}
                    </span>
                  </span>
                </div>

                <div
                  class="flex flex-wrap items-center justify-between gap-2 text-[12px] tabular-nums text-[var(--on-surface-variant)]"
                >
                  <div class="flex items-center gap-3">
                    <span>
                      Điểm:
                      <strong class="text-[var(--on-surface)]">
                        {{ hasNumber(proof.verified_score) ? formatScore(proof.verified_score) + '%' : '—' }}
                      </strong>
                    </span>
                    @if (hasNumber(proof.calibration_gap)) {
                      <span
                        [style.color]="
                          proof.is_illusion_of_competence
                            ? 'var(--warning)'
                            : 'var(--on-surface-variant)'
                        "
                      >
                        Lệch {{ formatSignedGap(proof.calibration_gap) }}
                      </span>
                    }
                    <span>{{ formatDate(proof.graded_at || proof.created_at) }}</span>
                  </div>

                  <a
                    [routerLink]="
                      proof.roadmap_id ? ['/roadmaps', proof.roadmap_id] : ['/roadmaps']
                    "
                    class="inline-flex items-center gap-1 font-medium"
                    [style.color]="
                      isProofAttention(proof.status) ? 'var(--warning)' : 'var(--primary)'
                    "
                  >
                    <span>{{ isProofAttention(proof.status) ? 'Ôn tập' : 'Xem chi tiết' }}</span>
                    <lucide-icon name="arrow-right" [size]="12" aria-hidden="true"></lucide-icon>
                  </a>
                </div>
              </li>
            }
          </ul>
        }
      </section>
    </div>
  `,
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
  readonly schedulingConceptKey = input<string | null>(null);
  readonly scheduleReview = output<DueConceptReviewDTO>();

  levelLabel(level: string | null | undefined): string {
    return level ? (LEVEL_LABELS[level] ?? level) : '';
  }

  formatTime(iso: string | null | undefined): string {
    return formatLocalDateTime(iso);
  }

  readonly retryMasteries = output<void>();
  readonly retryProofs = output<void>();

  protected readonly Math = Math;

  protected readonly masteryItems = computed<ConceptMasteryItemDTO[]>(
    () => this.conceptMasteries()?.items ?? [],
  );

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
        return 'var(--outline)';
      case 'NEEDS_REINFORCEMENT':
        return 'var(--warning)';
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
      case 'GRADED':
        return 'var(--intelligence)';
      default:
        return 'var(--on-surface-variant)';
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
