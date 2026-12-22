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
import { ErrorStateComponent } from '../../../shared/ui/error-state/error-state.component';
import {
  AnalyticsApiError,
  ConceptMasteryItemDTO,
  ConceptMasteryListResponseDTO,
  DueConceptReviewDTO,
  MilestoneProofSummaryDTO,
} from '../models/analytics.model';
import { formatLocalDateTime } from '../../../shared/utils/date-time';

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
  template: `
    <div class="space-y-5 lg:space-y-6">
      <!-- 0. Due Spaced Reviews (Warm Amber Actionable Banner) -->
      @if (dueReviewsError(); as err) {
        <ff-error-state
          data-testid="due-reviews-error"
          title="Không thể tải danh sách đến hạn ôn tập"
          [message]="err.message"
          [code]="err.code"
          [correlationId]="err.correlationId ?? null"
          [compact]="true"
          (retry)="retryDueReviews.emit()"
        />
      } @else if (dueReviews().length > 0) {
        <section
          data-testid="due-reviews-section"
          class="overflow-hidden rounded-xl border bg-[var(--surface-container-lowest)]"
          [style.border-color]="'color-mix(in srgb, var(--warning) 35%, var(--outline-variant))'"
          aria-labelledby="due-reviews-heading"
        >
          <div
            class="flex flex-wrap items-start justify-between gap-3 border-b px-5 py-4"
            [style.background-color]="'var(--warning-soft)'"
            [style.border-color]="'color-mix(in srgb, var(--warning) 22%, var(--outline-variant))'"
          >
            <div class="flex items-start gap-3">
              <span
                class="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-[var(--surface-container-lowest)] text-[var(--warning)]"
                aria-hidden="true"
              >
                <lucide-icon name="clock" [size]="16" />
              </span>
              <div>
                <h2 id="due-reviews-heading" class="font-sans text-[15px] font-semibold text-[var(--on-surface)]">
                  Đến hạn ôn tập ({{ dueReviews().length }})
                </h2>
                <p class="mt-0.5 text-xs text-[var(--on-surface-variant)] leading-relaxed">
                  Buổi ôn ngắt quãng kéo dài 20 phút. Hệ thống sẽ tạo bản nháp và chỉ thêm vào lịch sau khi bạn xác nhận.
                </p>
              </div>
            </div>
          </div>

          @if (scheduleReviewError(); as schedErr) {
            <div class="border-b border-[var(--hairline-subtle)] p-4">
              <ff-error-state
                data-testid="schedule-review-error"
                title="Không thể lên lịch ôn tập"
                [message]="schedErr.message"
                [code]="schedErr.code"
                [correlationId]="schedErr.correlationId ?? null"
                [showRetry]="false"
                [dismissible]="true"
                [compact]="true"
                (dismiss)="dismissScheduleReviewError.emit()"
              />
            </div>
          }

          <ul class="divide-y divide-[var(--hairline-subtle)]">
            @for (item of dueReviews(); track item.concept_key) {
              <li class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-5 py-3.5">
                <div class="min-w-0">
                  <p
                    class="line-clamp-2 break-words text-sm font-medium text-[var(--on-surface)]"
                    [title]="item.concept_name || item.concept_key"
                  >
                    {{ item.concept_name || item.concept_key }}
                  </p>
                  <p class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-[var(--on-surface-variant)] ff-tabular">
                    <span class="rounded-full bg-[var(--surface-container-low)] px-2 py-0.5 font-medium text-[var(--on-surface)]">
                      {{ levelLabel(item.mastery_level) }}
                    </span>
                    <span>Đến hạn {{ formatTime(item.next_review_at) }}</span>
                  </p>
                </div>
                <button
                  type="button"
                  [attr.data-testid]="'schedule-review-' + item.concept_key"
                  [disabled]="!item.roadmap_id || schedulingConceptKey() !== null"
                  (click)="scheduleReview.emit(item)"
                  class="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 text-xs font-medium whitespace-nowrap text-[var(--on-surface)] transition-colors duration-150 cursor-pointer hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  @if (schedulingConceptKey() === item.concept_key) {
                    <lucide-icon name="refresh-cw" [size]="13" class="animate-spin" aria-hidden="true" />
                    <span>Đang tìm giờ...</span>
                  } @else {
                    <span>Lên lịch ôn</span>
                  }
                </button>
              </li>
            }
          </ul>
        </section>
      }

      <!-- 1. Skill Mastery Matrix -->
      <section
        class="overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
        aria-labelledby="mastery-matrix-heading"
      >
        <div class="space-y-3 border-b border-[var(--outline-variant)] px-5 py-4">
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="space-y-1">
              <h2
                id="mastery-matrix-heading"
                class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
              >
                Mức độ làm chủ kiến thức
              </h2>
              <p class="max-w-2xl text-xs leading-relaxed text-[var(--on-surface-variant)]">
                Đối chiếu kết quả kiểm chứng thực tế với mức độ tự tin của bạn. “Lệch tự tin” xuất hiện khi mức tự tin cao hơn kết quả thực tế.
              </p>
            </div>

            <div class="flex flex-wrap items-center gap-4 text-xs text-[var(--on-surface-variant)]">
              <span class="inline-flex items-center gap-1.5">
                <span
                  class="h-1.5 w-3.5 rounded-full shrink-0"
                  [style.background-color]="'var(--primary)'"
                  aria-hidden="true"
                ></span>
                <span>Điểm kiểm chứng</span>
              </span>
              <span class="inline-flex items-center gap-1.5">
                <span
                  class="size-2.5 rounded-full border-2 border-[var(--surface-container-lowest)] bg-[var(--on-surface)] ring-1 ring-[var(--on-surface)] shrink-0"
                  aria-hidden="true"
                ></span>
                <span>Mức tự tin</span>
              </span>
            </div>
          </div>

          @if (masteryItems().length > 0) {
            <div class="flex flex-wrap items-center justify-between gap-3 pt-1">
              <!-- Interactive Filter Chips -->
              <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label="Lọc khái niệm theo mức độ">
                <button
                  type="button"
                  data-testid="mastery-filter-all"
                  [attr.aria-pressed]="masteryFilter() === 'all'"
                  (click)="masteryFilter.set('all')"
                  [class]="filterChipClass(masteryFilter() === 'all')"
                >
                  <span>Tất cả</span>
                  <span class="ff-tabular opacity-80" data-testid="mastery-total-count">{{ masteryItems().length }}</span>
                </button>
                <button
                  type="button"
                  data-testid="mastery-filter-attention"
                  [attr.aria-pressed]="masteryFilter() === 'attention'"
                  (click)="masteryFilter.set('attention')"
                  [class]="filterChipClass(masteryFilter() === 'attention')"
                >
                  <span>Cần chú ý</span>
                  <span class="ff-tabular opacity-80">{{ attentionCount() }}</span>
                </button>
                <button
                  type="button"
                  data-testid="mastery-filter-solid"
                  [attr.aria-pressed]="masteryFilter() === 'solid'"
                  (click)="masteryFilter.set('solid')"
                  [class]="filterChipClass(masteryFilter() === 'solid')"
                >
                  <span>Đã vững</span>
                  <span class="ff-tabular opacity-80">{{ solidCount() }}</span>
                </button>
              </div>

              @if ((conceptMasteries()?.illusion_of_competence_count ?? 0) > 0) {
                <span
                  data-testid="mastery-illusion-summary-badge"
                  class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ff-tabular"
                  [style.background-color]="'var(--warning-soft)'"
                  [style.color]="'var(--warning)'"
                >
                  <lucide-icon name="alert-triangle" [size]="13" aria-hidden="true" />
                  <span>{{ conceptMasteries()?.illusion_of_competence_count }} lệch tự tin</span>
                </span>
              }
            </div>
          }
        </div>

        <!-- Subtle Warm Notice Banner when Illusion of Competence > 0 -->
        @if ((conceptMasteries()?.illusion_of_competence_count ?? 0) > 0) {
          <div
            role="status"
            data-testid="illusion-of-competence-banner"
            class="flex items-start gap-2.5 border-b border-[var(--outline-variant)] px-5 py-3 text-xs leading-relaxed text-[var(--on-surface)]"
            [style.background-color]="'var(--warning-soft)'"
          >
            <lucide-icon name="alert-triangle" [size]="15" class="mt-0.5 shrink-0 text-[var(--warning)]" aria-hidden="true" />
            <span>
              Có <strong class="ff-tabular font-semibold">{{ conceptMasteries()?.illusion_of_competence_count }}</strong>
              chủ đề bạn đánh giá tự tin cao hơn kết quả kiểm chứng. Nên ôn tập lại trước khi chuyển sang cột mốc mới.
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
              <div class="grid grid-cols-1 items-center gap-4 px-5 py-4 md:grid-cols-12">
                <div class="space-y-1.5 md:col-span-4">
                  <div class="h-4 w-44 rounded bg-[var(--surface-container-high)]"></div>
                  <div class="h-3 w-24 rounded bg-[var(--surface-container-low)]"></div>
                </div>
                <div class="md:col-span-4">
                  <div class="h-1.5 w-full rounded bg-[var(--surface-container-high)]"></div>
                </div>
                <div class="flex justify-end md:col-span-4">
                  <div class="h-4 w-28 rounded bg-[var(--surface-container-high)]"></div>
                </div>
              </div>
            }
          </div>
        } @else if (masteryItems().length === 0) {
          <!-- Clean Borderless Inline Empty State -->
          <div data-testid="mastery-empty" class="flex flex-col items-center justify-center px-5 py-10 text-center">
            <div class="grid size-11 place-items-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]" aria-hidden="true">
              <lucide-icon name="compass" [size]="20" />
            </div>
            <h3 class="mt-3 text-[15px] font-semibold text-[var(--on-surface)]">
              Chưa có dữ liệu về mức độ làm chủ
            </h3>
            <p class="mt-1 max-w-md text-xs leading-relaxed text-[var(--on-surface-variant)]">
              Khi bạn học và hoàn thành bài kiểm chứng tại các cột mốc, mức độ nắm vững từng khái niệm sẽ được tổng hợp tại đây.
            </p>
            <a
              routerLink="/roadmaps"
              class="mt-4 inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] no-underline transition-colors duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)]"
            >
              <span>Xem lộ trình học</span>
              <lucide-icon name="arrow-right" [size]="14" aria-hidden="true" />
            </a>
          </div>
        } @else if (filteredMasteryItems().length === 0) {
          <div class="flex flex-col items-center justify-center px-5 py-8 text-center">
            <p class="text-sm font-medium text-[var(--on-surface)]">
              Không có khái niệm nào khớp bộ lọc này
            </p>
            <button
              type="button"
              (click)="masteryFilter.set('all')"
              class="mt-3 inline-flex min-h-10 items-center rounded-full border border-[var(--outline-variant)] px-4 text-xs font-medium text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] cursor-pointer"
            >
              Xem tất cả khái niệm
            </button>
          </div>
        } @else {
          <ul
            class="divide-y divide-[var(--hairline-subtle)]"
            aria-label="Danh sách năng lực theo từng khái niệm"
          >
            @for (item of filteredMasteryItems(); track item.id) {
              <li
                class="grid grid-cols-1 items-center gap-3 px-5 py-4 md:grid-cols-12 md:gap-4"
                data-testid="concept-mastery-row"
              >
                <!-- Left: Concept Name + Readable Level Badge -->
                <div class="min-w-0 md:col-span-4">
                  <h3 class="break-words font-sans text-sm font-semibold text-[var(--on-surface)]">
                    {{ item.concept_name }}
                  </h3>
                  <div class="mt-1 flex flex-wrap items-center gap-1.5">
                    <span
                      class="inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium"
                      [style.background-color]="statusBg(item.status)"
                      [style.color]="statusColor(item.status)"
                    >
                      <span
                        class="size-1.5 rounded-full shrink-0"
                        [style.background-color]="statusColor(item.status)"
                        aria-hidden="true"
                      ></span>
                      <span>{{ statusLabel(item.status) }}</span>
                    </span>
                  </div>
                </div>

                <!-- Middle: Single-track Dual-Indicator Meter -->
                <div class="md:col-span-4">
                  <div
                    class="relative h-1.5 w-full rounded-full bg-[var(--surface-container-high)]"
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
                        class="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 size-2.5 rounded-full bg-[var(--on-surface)] ring-2 ring-[var(--surface-container-lowest)]"
                        [style.left.%]="confidencePct(item.confidence_score)"
                        [attr.title]="'Mức tự tin: ' + confidencePct(item.confidence_score) + '%'"
                        aria-hidden="true"
                      ></span>
                    }
                  </div>
                </div>

                <!-- Right: Tabular Mastery % + Calibration Gap -->
                <div class="flex flex-wrap items-center gap-x-3 gap-y-1.5 ff-tabular md:col-span-4 md:justify-end">
                  <span class="text-xs text-[var(--on-surface-variant)]">
                    Kiểm chứng <strong class="font-semibold text-[var(--on-surface)]">{{ formatPct(item.mastery_pct) }}%</strong>
                  </span>
                  @if (hasNumber(item.confidence_score)) {
                    <span class="text-xs text-[var(--on-surface-variant)]">
                      Tự tin <strong class="font-semibold text-[var(--on-surface)]">{{ confidencePct(item.confidence_score) }}%</strong>
                    </span>
                  }
                  @if (item.is_illusion_of_competence) {
                    <span
                      data-testid="illusion-warning-badge"
                      class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium"
                      [style.background-color]="'var(--warning-soft)'"
                      [style.color]="'var(--warning)'"
                    >
                      <lucide-icon name="alert-triangle" [size]="11" aria-hidden="true" />
                      <span>
                        @if (hasNumber(item.calibration_gap)) {
                          {{ formatSignedGap(item.calibration_gap) }}
                        }
                        Lệch tự tin
                      </span>
                    </span>
                  } @else if (hasNumber(item.calibration_gap)) {
                    <span class="text-xs text-[var(--on-surface-variant)]">
                      Chênh {{ formatSignedGap(item.calibration_gap) }}
                    </span>
                  }
                </div>
              </li>
            }
          </ul>
        }
      </section>

      <!-- 2. Milestone Proof History Table (Prove Mode) -->
      <section
        class="overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
        aria-labelledby="proof-history-heading"
      >
        <div class="flex items-center justify-between gap-2 border-b border-[var(--outline-variant)] px-5 py-4">
          <h2
            id="proof-history-heading"
            class="font-sans text-[15px] font-semibold text-[var(--on-surface)]"
          >
            Lịch sử kiểm chứng cột mốc (Prove Mode)
          </h2>
          <span class="shrink-0 rounded-full bg-[var(--surface-container-low)] px-2.5 py-0.5 text-xs font-medium ff-tabular text-[var(--on-surface-variant)]">
            {{ proofs().length }} bài kiểm chứng
          </span>
        </div>

        @if (proofsError(); as err) {
          <div class="p-5">
            <ff-error-state
              title="Không thể tải kết quả kiểm chứng"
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
              <div class="h-11 w-full rounded-lg bg-[var(--surface-container-low)]"></div>
            }
          </div>
        } @else if (proofs().length === 0) {
          <!-- Clean Borderless Inline Empty State -->
          <div data-testid="proofs-empty" class="flex flex-col items-center justify-center px-5 py-10 text-center">
            <div class="grid size-11 place-items-center rounded-full bg-[var(--primary-soft)] text-[var(--primary)]" aria-hidden="true">
              <lucide-icon name="award" [size]="20" />
            </div>
            <h3 class="mt-3 text-[15px] font-semibold text-[var(--on-surface)]">
              Chưa có bài kiểm chứng nào
            </h3>
            <p class="mt-1 max-w-md text-xs leading-relaxed text-[var(--on-surface-variant)]">
              Kết quả chấm điểm và độ lệch tự tin sẽ xuất hiện sau khi bạn hoàn thành kiểm chứng kiến thức tại một cột mốc.
            </p>
            <a
              routerLink="/roadmaps"
              class="mt-4 inline-flex min-h-11 items-center gap-1.5 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-5 py-2 text-xs font-medium text-[var(--on-surface)] no-underline transition-colors duration-150 hover:border-[var(--primary)] hover:bg-[var(--primary-soft)] hover:text-[var(--primary)]"
            >
              <span>Xem lộ trình</span>
              <lucide-icon name="arrow-right" [size]="14" aria-hidden="true" />
            </a>
          </div>
        } @else {
          <!-- Desktop Table (>= 768px) -->
          <div class="hidden md:block overflow-x-auto">
            <table
              class="w-full text-left border-collapse"
              aria-label="Bảng kết quả kiểm chứng kiến thức theo cột mốc"
            >
              <thead>
                <tr class="border-b border-[var(--outline-variant)] bg-[var(--surface-container-low)]/50 text-xs font-medium text-[var(--on-surface-variant)]">
                  <th scope="col" class="px-5 py-3">Cột mốc</th>
                  <th scope="col" class="px-4 py-3">Trạng thái</th>
                  <th scope="col" class="px-4 py-3 text-right">Điểm</th>
                  <th scope="col" class="px-4 py-3 text-right">Độ lệch</th>
                  <th scope="col" class="px-4 py-3 text-right">Ngày chấm</th>
                  <th scope="col" class="px-5 py-3 text-right">
                    <span class="sr-only">Hành động</span>
                  </th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[var(--hairline-subtle)] text-[13px]">
                @for (proof of proofs(); track proof.id) {
                  <tr
                    data-testid="proof-history-row"
                    class="transition-colors duration-150 hover:bg-[var(--surface-container-low)]/60"
                  >
                    <td class="max-w-[300px] px-5 py-3.5 font-medium text-[var(--on-surface)]">
                      <div class="truncate">
                        {{ proof.milestone_title || 'Cột mốc kiểm chứng' }}
                      </div>
                    </td>
                    <td class="px-4 py-3.5">
                      <span
                        class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium"
                        [style.background-color]="proofStatusBg(proof.status)"
                        [style.color]="proofStatusColor(proof.status)"
                      >
                        <lucide-icon [name]="proofStatusIcon(proof.status)" [size]="12" aria-hidden="true" />
                        <span>{{ proofStatusLabel(proof.status) }}</span>
                      </span>
                    </td>
                    <td
                      class="px-4 py-3.5 text-right ff-tabular font-semibold"
                      [style.color]="isProofAttention(proof.status) ? 'var(--warning)' : 'var(--on-surface)'"
                    >
                      @if (hasNumber(proof.verified_score)) {
                        {{ formatScore(proof.verified_score) }}%
                      } @else {
                        <span class="font-normal text-[var(--on-surface-variant)]">—</span>
                      }
                    </td>
                    <td class="px-4 py-3.5 text-right ff-tabular">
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
                    <td class="px-4 py-3.5 text-right ff-tabular text-[var(--on-surface-variant)]">
                      {{ formatDate(proof.graded_at || proof.created_at) }}
                    </td>
                    <td class="px-5 py-3.5 text-right">
                      <a
                        [routerLink]="proof.roadmap_id ? ['/roadmaps', proof.roadmap_id] : ['/roadmaps']"
                        class="inline-flex min-h-9 items-center gap-1 rounded-full px-2.5 text-xs font-medium no-underline transition-colors hover:bg-[var(--surface-container-low)]"
                        [style.color]="isProofAttention(proof.status) ? 'var(--warning)' : 'var(--primary)'"
                        [attr.aria-label]="
                          'Đi tới lộ trình để ôn tập hoặc kiểm chứng ' +
                          (proof.milestone_title || 'cột mốc')
                        "
                      >
                        <span>{{ isProofAttention(proof.status) ? 'Ôn tập' : 'Xem chi tiết' }}</span>
                        <lucide-icon name="arrow-right" [size]="12" aria-hidden="true" />
                      </a>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>

          <!-- Mobile Card View (< 768px) -->
          <ul class="md:hidden divide-y divide-[var(--hairline-subtle)]">
            @for (proof of proofs(); track proof.id) {
              <li class="px-5 py-4 space-y-2.5">
                <div class="flex items-start justify-between gap-3">
                  <span class="text-sm font-semibold text-[var(--on-surface)]">
                    {{ proof.milestone_title || 'Cột mốc kiểm chứng' }}
                  </span>
                  <span
                    class="inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium"
                    [style.background-color]="proofStatusBg(proof.status)"
                    [style.color]="proofStatusColor(proof.status)"
                  >
                    <lucide-icon [name]="proofStatusIcon(proof.status)" [size]="11" aria-hidden="true" />
                    <span>{{ proofStatusLabel(proof.status) }}</span>
                  </span>
                </div>

                <div class="flex flex-wrap items-center justify-between gap-2 text-xs ff-tabular text-[var(--on-surface-variant)]">
                  <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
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
                    [routerLink]="proof.roadmap_id ? ['/roadmaps', proof.roadmap_id] : ['/roadmaps']"
                    class="inline-flex min-h-10 items-center gap-1 font-medium no-underline"
                    [style.color]="isProofAttention(proof.status) ? 'var(--warning)' : 'var(--primary)'"
                  >
                    <span>{{ isProofAttention(proof.status) ? 'Ôn tập' : 'Xem chi tiết' }}</span>
                    <lucide-icon name="arrow-right" [size]="12" aria-hidden="true" />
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
