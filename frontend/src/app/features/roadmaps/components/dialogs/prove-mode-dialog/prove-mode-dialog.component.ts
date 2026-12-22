import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { CommonModule, DecimalPipe } from '@angular/common';
import { Subscription } from 'rxjs';
import {
  LucideAngularModule,
  LUCIDE_ICONS,
  LucideIconProvider,
  X,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Send,
  BookOpen,
  ShieldCheck,
  CalendarPlus,
} from 'lucide-angular';
import { AppConfirmService } from '../../../../../core/services/app-confirm.service';
import { AppToastService } from '../../../../../core/services/app-toast.service';
import { AlertBannerComponent } from '../../../../../shared/ui/alert-banner/alert-banner.component';
import {
  ProveModeService,
  LatestMilestoneProofResponseDTO,
  MilestoneProofResponseDTO,
} from '../../../services/prove-mode.service';
import {
  PROVE_MIN_ANSWER_CHARS,
  ProveBannerState,
  ProveQuestionFeedback,
  RevisionSlotView,
  describeProveBlock,
  formatLocalDateTime,
  isRetakeLocked,
  mistakeLabel,
  roleLabel,
  toRevisionSlotView,
} from '../../../utils/prove-mode.presenter';

interface ParsedProofQuestion {
  readonly id: string;
  readonly prompt: string;
  readonly topic?: string;
}

interface ParsedAnswerEvidence {
  readonly question_id: string;
  readonly evidence: string;
  readonly is_addressed: boolean;
}

interface ProofResultView {
  readonly id: string;
  readonly milestone_id: string;
  readonly status: string;
  readonly score: number;
  readonly confidence: number;
  readonly corrective_action: string | null;
  readonly is_verified: boolean;
  readonly calibration_error: number | null;
  readonly answer_evidence: readonly ParsedAnswerEvidence[];
  readonly question_feedback: readonly ProveQuestionFeedback[];
  readonly mistake_summary: readonly string[];
  readonly next_attempt_allowed_at: string | null;
  readonly remediation_available: boolean;
  readonly attempt_no: number;
}

type RevisionState = 'none' | 'proposing' | 'proposed' | 'applying' | 'applied';

type ProvePhase = 'loading' | 'idle' | 'generating' | 'answering' | 'submitting' | 'result';
type RetryAction = 'loadLatest' | 'generate' | 'submit' | null;

@Component({
  selector: 'app-prove-mode-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [CommonModule, DecimalPipe, LucideAngularModule, AlertBannerComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        X,
        Sparkles,
        CheckCircle2,
        AlertTriangle,
        RefreshCw,
        Send,
        BookOpen,
        ShieldCheck,
        CalendarPlus,
      }),
    },
  ],
  template: `
    @if (open()) {
      <div
        class="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] transition-opacity"
        (click)="onClose()"
        aria-hidden="true"
      ></div>

      <div
        class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 pointer-events-none"
        (keydown.escape)="onClose()"
      >
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="prove-mode-dialog-title"
          data-testid="prove-mode-dialog"
          class="pointer-events-auto w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#EAE8E7] bg-[#FBF9F8] text-[#1B1C1C] shadow-2xl flex flex-col"
        >
          <!-- Header -->
          <div class="flex items-start justify-between gap-4 px-6 py-5 bg-white border-b border-[#EAE8E7] rounded-t-2xl">
            <div class="space-y-1 min-w-0">
              <div class="inline-flex items-center gap-1.5 text-[11px] uppercase tracking-widest text-[var(--primary)] font-semibold">
                <lucide-icon name="shield-check" [size]="14" aria-hidden="true"></lucide-icon>
                <span>Kiểm tra kiến thức</span>
              </div>
              <h2
                id="prove-mode-dialog-title"
                class="text-lg sm:text-xl font-semibold text-[#1B1C1C] leading-snug break-words"
              >
                {{ milestoneTitle() || 'Kiểm tra hiểu sâu chặng học' }}
              </h2>
            </div>

            <button
              type="button"
              data-testid="prove-close-btn"
              aria-label="Đóng hộp thoại chứng minh kiến thức"
              (click)="onClose()"
              class="p-2 rounded-xl text-[#656464] hover:text-[#1B1C1C] hover:bg-neutral-100 transition-colors cursor-pointer shrink-0"
            >
              <lucide-icon name="x" [size]="18" aria-hidden="true"></lucide-icon>
            </button>
          </div>

          <!-- Body -->
          <div class="p-6 space-y-5 flex-1">
            <!-- Status / Guardrail / Error Banner -->
            @if (noticeBanner(); as banner) {
              <div data-testid="prove-error-banner">
                <ff-alert-banner
                  [severity]="banner.severity"
                  [title]="banner.title"
                  [message]="banner.message"
                >
                  @if (lastFailedAction()) {
                    <button
                      ffAlertActions
                      type="button"
                      data-testid="prove-retry-btn"
                      (click)="onRetry()"
                      class="inline-flex min-h-8 cursor-pointer items-center justify-center gap-1.5 rounded-full bg-[var(--primary)] px-3.5 py-1 text-xs font-medium text-[var(--on-primary)] transition-opacity duration-150 hover:opacity-90"
                    >
                      <lucide-icon name="refresh-cw" [size]="14" aria-hidden="true"></lucide-icon>
                      <span>{{ lastFailedAction() === 'submit' ? 'Thử chấm lại' : 'Thử lại' }}</span>
                    </button>
                  }
                </ff-alert-banner>
              </div>
            }

            <!-- Loading / Generating / Submitting States -->
            @if (phase() === 'loading' || phase() === 'generating' || phase() === 'submitting') {
              <div
                role="status"
                aria-live="polite"
                data-testid="prove-loading-state"
                class="p-8 rounded-2xl border border-[#EAE8E7] bg-white flex flex-col items-center justify-center gap-3 text-center"
              >
                <div class="w-8 h-8 border-2 border-[var(--primary)]/25 border-t-[var(--primary)] rounded-full animate-spin"></div>
                <p class="text-sm font-semibold text-[#1B1C1C]">
                  @if (phase() === 'loading') {
                    Đang tải trạng thái kiểm tra kiến thức...
                  } @else if (phase() === 'generating') {
                    AI đang tạo 3 câu hỏi kiểm tra hiểu sâu...
                  } @else {
                    Máy chủ đang chấm điểm và đối chiếu mức độ tự tin...
                  }
                </p>
                <p class="text-xs text-[#656464]">
                  Vui lòng đợi trong giây lát, không đóng cửa sổ nếu bạn đang nộp bài.
                </p>
              </div>
            }

            <!-- Idle State: No proof yet -->
            @if (phase() === 'idle') {
              <div
                data-testid="prove-idle-state"
                class="p-6 sm:p-8 rounded-2xl border border-[#EAE8E7] bg-white text-center space-y-4"
              >
                <div class="w-12 h-12 rounded-2xl bg-[var(--primary-soft)] border border-[var(--primary)]/25 text-[var(--primary)] flex items-center justify-center mx-auto">
                  <lucide-icon name="book-open" [size]="20" aria-hidden="true"></lucide-icon>
                </div>
                <div class="space-y-1.5 max-w-md mx-auto">
                  <h3 class="text-base font-semibold text-[#1B1C1C]">
                    Sẵn sàng kiểm chứng kiến thức chặng này?
                  </h3>
                  <p class="text-xs sm:text-sm text-[#656464] leading-relaxed">
                    AI sẽ sinh 3 câu hỏi gợi nhớ chủ động (Active Recall) bám sát nội dung chặng học. Kết quả được chấm điểm tất định và lưu vào hồ sơ làm chủ kiến thức của bạn.
                  </p>
                </div>
                <div class="pt-1">
                  <button
                    type="button"
                    data-testid="prove-generate-btn"
                    (click)="onGenerateQuestions()"
                    class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs sm:text-sm font-semibold text-white bg-[var(--primary)] hover:bg-[var(--primary-container)] transition-colors shadow-xs cursor-pointer"
                  >
                    <lucide-icon name="sparkles" [size]="16" aria-hidden="true"></lucide-icon>
                    <span>Bắt đầu kiểm tra kiến thức</span>
                  </button>
                </div>
              </div>
            }

            <!-- Answering State -->
            @if (phase() === 'answering') {
              <div data-testid="prove-questions-form" class="space-y-5">
                <div class="space-y-4">
                  @for (q of questions(); track q.id; let idx = $index) {
                    <div
                      [attr.data-testid]="'prove-question-card-' + idx"
                      class="p-4 sm:p-5 rounded-2xl border border-[#EAE8E7] bg-white space-y-2.5"
                    >
                      <div class="flex items-start justify-between gap-2">
                        <label
                          [attr.for]="'prove-answer-' + q.id"
                          class="text-sm font-semibold text-[#1B1C1C] leading-snug"
                        >
                          <span class="text-xs tabular-nums text-[var(--primary)] mr-1.5">Câu {{ idx + 1 }}.</span>
                          {{ q.prompt }}
                        </label>
                      </div>
                      <textarea
                        [id]="'prove-answer-' + q.id"
                        [attr.data-testid]="'prove-answer-input-' + idx"
                        rows="3"
                        [value]="answersByQuestionId()[q.id] || ''"
                        (input)="onAnswerChange(q.id, $event)"
                        placeholder="Trình bày câu trả lời bằng ngôn ngữ của bạn..."
                        [attr.aria-describedby]="'prove-answer-hint-' + q.id"
                        class="w-full px-3.5 py-2.5 rounded-xl border border-[#EAE8E7] bg-[#FBF9F8] text-sm text-[#1B1C1C] focus:outline-none focus:bg-white focus:border-[var(--primary)] focus:ring-1 focus:ring-[var(--primary)] transition-colors resize-y"
                      ></textarea>
                      @if (isAnswerTooShort(q.id)) {
                        <p
                          [id]="'prove-answer-hint-' + q.id"
                          [attr.data-testid]="'prove-answer-hint-' + idx"
                          class="text-[11px] text-[var(--warning)]"
                        >
                          Cần ít nhất {{ minAnswerChars }} ký tự — câu bỏ trống hoặc quá ngắn được 0 điểm.
                        </p>
                      }
                    </div>
                  }
                </div>

                <!-- Confidence Calibration Slider -->
                <div class="p-4 sm:p-5 rounded-2xl border border-[#EAE8E7] bg-white space-y-3">
                  <div class="flex items-center justify-between gap-2">
                    <label
                      for="prove-confidence-slider"
                      class="text-xs uppercase tracking-wider font-semibold text-[#1B1C1C]"
                    >
                      Mức độ tự tin của bạn trước khi chấm điểm
                    </label>
                    <span
                      data-testid="prove-confidence-value"
                      class="px-2.5 py-0.5 rounded-full text-xs tabular-nums font-semibold bg-[var(--primary-soft)] text-[var(--primary)] border border-[var(--primary)]/25"
                    >
                      {{ confidencePercent() }}%
                    </span>
                  </div>
                  <input
                    id="prove-confidence-slider"
                    data-testid="prove-confidence-slider"
                    type="range"
                    min="0"
                    max="100"
                    step="5"
                    [value]="confidencePercent()"
                    (input)="onConfidenceChange($event)"
                    class="w-full accent-[var(--primary)] cursor-pointer"
                  />
                  <div class="flex justify-between text-[11px] tabular-nums text-[#656464]">
                    <span>0% (Chưa chắc chắn)</span>
                    <span>50% (Tạm ổn)</span>
                    <span>100% (Rất tự tin)</span>
                  </div>
                </div>

                <!-- Actions -->
                <div class="flex items-center justify-end gap-3 pt-1">
                  <button
                    type="button"
                    (click)="onClose()"
                    class="px-4 py-2.5 rounded-full text-xs font-semibold border border-[#EAE8E7] bg-white text-[#656464] hover:text-[#1B1C1C] hover:bg-neutral-100 transition-colors cursor-pointer"
                  >
                    Hủy
                  </button>
                  <button
                    type="button"
                    data-testid="prove-submit-btn"
                    [disabled]="!hasAnyAnswer()"
                    (click)="onSubmitAnswers()"
                    class="inline-flex items-center gap-2 px-5 py-2.5 rounded-full text-xs sm:text-sm font-semibold text-white bg-[var(--primary)] hover:bg-[var(--primary-container)] transition-colors shadow-xs cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
                  >
                    <lucide-icon name="send" [size]="14" aria-hidden="true"></lucide-icon>
                    <span>{{ lastFailedAction() === 'submit' ? 'Thử chấm lại' : 'Nộp bài kiểm tra' }}</span>
                  </button>
                </div>
              </div>
            }

            <!-- Result State -->
            @if (phase() === 'result' && result(); as r) {
              <div data-testid="prove-result-panel" class="space-y-5">
                <!-- Score Summary Card -->
                <div
                  class="p-5 sm:p-6 rounded-2xl border bg-white space-y-4"
                  [ngClass]="r.status === 'PASSED' ? 'border-[var(--primary)]/25' : 'border-[var(--warning)]/30'"
                >
                  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div class="space-y-1">
                      <span
                        data-testid="prove-result-status"
                        class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold uppercase border"
                        [ngClass]="
                          r.status === 'PASSED'
                            ? 'bg-[var(--primary-soft)] text-[var(--primary)] border-[var(--primary)]/25'
                            : 'bg-[var(--warning-soft)] text-[var(--warning)] border-[var(--warning)]/30'
                        "
                      >
                        <lucide-icon
                          [name]="r.status === 'PASSED' ? 'check-circle-2' : 'alert-triangle'"
                          [size]="14"
                         aria-hidden="true"></lucide-icon>
                        <span>
                          {{ r.status === 'PASSED' ? 'Đã đạt chuẩn' : 'Cần ôn tập thêm' }}
                        </span>
                      </span>
                      <p class="text-xs text-[#656464] pt-1">
                        {{ r.is_verified ? 'Kết quả đã được xác thực và lưu vào hồ sơ làm chủ kiến thức.' : 'Kết quả đang chờ xác thực bổ sung.' }}
                      </p>
                    </div>

                    <div class="text-left sm:text-right">
                      <span class="text-[11px] uppercase tracking-wider text-[#656464] block">
                        Điểm đánh giá
                      </span>
                      <div
                        data-testid="prove-result-score"
                        class="text-3xl font-semibold tabular-nums text-[#1B1C1C]"
                      >
                        {{ r.score }}<span class="text-base font-normal text-[#656464]">/100</span>
                      </div>
                    </div>
                  </div>

                  <!-- Calibration Telemetry -->
                  <div class="grid grid-cols-2 gap-3 pt-3 border-t border-[#EAE8E7]">
                    <div class="p-3 rounded-xl bg-[#FBF9F8] border border-[#EAE8E7]">
                      <span class="text-[10px] uppercase tracking-wider text-[#656464] block">
                        Độ tự tin đã khai báo
                      </span>
                      <span class="text-sm tabular-nums font-semibold text-[#1B1C1C]">
                        {{ r.confidence * 100 | number: '1.0-0' }}%
                      </span>
                    </div>
                    <div class="p-3 rounded-xl bg-[#FBF9F8] border border-[#EAE8E7]">
                      <span class="text-[10px] uppercase tracking-wider text-[#656464] block">
                        Độ lệch tự đánh giá
                      </span>
                      <span class="text-sm tabular-nums font-semibold text-[#1B1C1C]">
                        @if (r.calibration_error !== null && r.calibration_error !== undefined) {
                          {{ r.calibration_error | number: '1.2-2' }}
                        } @else {
                          —
                        }
                      </span>
                    </div>
                  </div>

                  <!-- Corrective Action -->
                  @if (r.corrective_action) {
                    <div
                      data-testid="prove-corrective-action"
                      class="p-4 rounded-xl border border-[var(--primary)]/25 bg-[var(--primary-soft)] space-y-1"
                    >
                      <span class="text-[11px] uppercase tracking-wider font-semibold text-[var(--primary)] block">
                        Gợi ý hành động tiếp theo
                      </span>
                      <p class="text-xs sm:text-sm text-[#1B1C1C] leading-relaxed">
                        {{ r.corrective_action }}
                      </p>
                    </div>
                  }

                  @if (r.mistake_summary.length > 0) {
                    <div class="flex flex-wrap items-center gap-2" data-testid="prove-mistake-summary">
                      <span class="text-[11px] uppercase tracking-wider text-[#656464]">
                        Nguyên nhân lỗ hổng:
                      </span>
                      @for (m of r.mistake_summary; track m) {
                        <span class="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[var(--warning-soft)] text-[var(--warning)] border border-[var(--warning)]/30">
                          {{ mistakeText(m) }}
                        </span>
                      }
                    </div>
                  }
                </div>

                <!-- Remediation: deterministic 20-min REVISION draft, applied only by the learner -->
                @if (r.remediation_available && roadmapId()) {
                  <div
                    data-testid="prove-remediation-card"
                    class="p-4 sm:p-5 rounded-2xl border border-[#EAE8E7] bg-white space-y-3"
                  >
                    @switch (revisionState()) {
                      @case ('none') {
                        <p class="text-xs sm:text-sm text-[#1B1C1C] leading-relaxed">
                          Thêm một buổi ôn tập bù 20 phút vào khung giờ rảnh gần nhất, tập trung đúng các ý bạn chưa đạt.
                        </p>
                        <button
                          type="button"
                          data-testid="prove-propose-revision-btn"
                          (click)="onProposeRevision()"
                          class="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-xs font-semibold text-white bg-[var(--primary)] hover:bg-[var(--primary-container)] transition-colors cursor-pointer"
                        >
                          <lucide-icon name="calendar-plus" [size]="14" aria-hidden="true"></lucide-icon>
                          <span>Đề xuất buổi ôn tập bù</span>
                        </button>
                      }
                      @case ('proposing') {
                        <p role="status" class="text-xs text-[#656464]">Đang tìm khung giờ rảnh phù hợp...</p>
                      }
                      @case ('applying') {
                        <p role="status" class="text-xs text-[#656464]">Đang thêm buổi ôn vào lịch...</p>
                      }
                      @case ('applied') {
                        <p data-testid="prove-revision-applied" class="text-xs sm:text-sm text-[var(--primary)] font-semibold">
                          Đã thêm buổi ôn tập vào lịch. Hoàn thành buổi ôn trước khi làm lại bài kiểm tra.
                        </p>
                      }
                      @case ('proposed') {
                        @if (revisionSlot(); as slot) {
                          <div class="space-y-1" data-testid="prove-revision-slot">
                            <p class="text-sm font-semibold text-[#1B1C1C]">{{ slot.title }}</p>
                            <p class="text-xs text-[#656464]">
                              {{ formatTime(slot.startIso) }} · {{ slot.durationMinutes }} phút (bản nháp, chưa ghi vào lịch)
                            </p>
                          </div>
                          <div class="flex flex-wrap gap-2">
                            <button
                              type="button"
                              data-testid="prove-apply-revision-btn"
                              (click)="onApplyRevision()"
                              class="inline-flex items-center gap-2 px-4 py-2.5 rounded-full text-xs font-semibold text-white bg-[var(--primary)] hover:bg-[var(--primary-container)] transition-colors cursor-pointer"
                            >
                              Áp dụng vào lịch
                            </button>
                            <button
                              type="button"
                              (click)="revisionState.set('none')"
                              class="px-4 py-2.5 rounded-full text-xs font-semibold border border-[#EAE8E7] bg-white text-[#656464] hover:text-[#1B1C1C] transition-colors cursor-pointer"
                            >
                              Để sau
                            </button>
                          </div>
                        }
                      }
                    }
                  </div>
                }

                <!-- Per-Question Feedback (v2: points per role + Mistake Intelligence) -->
                @if (r.question_feedback.length > 0) {
                  <div class="space-y-2.5" data-testid="prove-question-feedback">
                    <h3 class="text-xs uppercase tracking-wider font-semibold text-[#656464]">
                      Chi tiết đánh giá từng câu trả lời
                    </h3>
                    <div class="space-y-2">
                      @for (fb of r.question_feedback; track fb.question_id; let idx = $index) {
                        <div class="p-3.5 rounded-xl border border-[#EAE8E7] bg-white space-y-1.5">
                          <div class="flex items-center justify-between gap-3">
                            <span class="text-xs tabular-nums font-semibold text-[#1B1C1C]">
                              Câu {{ idx + 1 }} · {{ roleText(fb.role) }}
                            </span>
                            <span class="text-xs tabular-nums font-semibold text-[#1B1C1C]">
                              {{ fb.points }}/{{ fb.max_points }}
                            </span>
                          </div>
                          <p class="text-xs text-[#656464] leading-relaxed">{{ fb.evidence }}</p>
                          @if (fb.mistake_category) {
                            <span class="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[var(--warning-soft)] text-[var(--warning)] border border-[var(--warning)]/30">
                              {{ mistakeText(fb.mistake_category) }}
                            </span>
                          }
                        </div>
                      }
                    </div>
                  </div>
                } @else if (r.answer_evidence.length > 0) {
                  <div class="space-y-2.5">
                    <h3 class="text-xs uppercase tracking-wider font-semibold text-[#656464]">
                      Chi tiết đánh giá từng câu trả lời
                    </h3>
                    <div class="space-y-2">
                      @for (ev of r.answer_evidence; track ev.question_id; let idx = $index) {
                        <div class="p-3.5 rounded-xl border border-[#EAE8E7] bg-white flex items-start justify-between gap-3">
                          <div class="space-y-1 min-w-0">
                            <div class="text-xs tabular-nums font-semibold text-[#1B1C1C]">
                              Câu {{ idx + 1 }}
                            </div>
                            <p class="text-xs text-[#656464] leading-relaxed">
                              {{ ev.evidence }}
                            </p>
                          </div>
                          <span
                            class="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase shrink-0 border"
                            [ngClass]="
                              ev.is_addressed
                                ? 'bg-[var(--primary-soft)] text-[var(--primary)] border-[var(--primary)]/25'
                                : 'bg-[var(--error-soft)] text-[var(--error)] border-[var(--error)]/25'
                            "
                          >
                            {{ ev.is_addressed ? 'Đạt ý' : 'Còn thiếu' }}
                          </span>
                        </div>
                      }
                    </div>
                  </div>
                }

                <!-- Footer Actions -->
                <div class="flex flex-col sm:flex-row items-stretch sm:items-center justify-end gap-2.5 pt-1">
                  @if (r.status !== 'PASSED') {
                    <button
                      type="button"
                      data-testid="prove-retake-btn"
                      [disabled]="retakeLocked()"
                      (click)="onGenerateQuestions()"
                      class="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-full text-xs font-semibold border border-[#EAE8E7] bg-white text-[#1B1C1C] hover:border-[var(--primary)] hover:text-[var(--primary)] transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      <lucide-icon name="refresh-cw" [size]="14" aria-hidden="true"></lucide-icon>
                      <span>
                        {{ retakeLocked() ? 'Làm lại sau ' + formatTime(r.next_attempt_allowed_at) : 'Làm bài kiểm tra mới' }}
                      </span>
                    </button>
                  }
                  <button
                    type="button"
                    (click)="onClose()"
                    class="inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded-full text-xs font-semibold text-white bg-[var(--primary)] hover:bg-[var(--primary-container)] transition-colors cursor-pointer"
                  >
                    <span>Hoàn tất</span>
                  </button>
                </div>
              </div>
            }
          </div>
        </div>
      </div>
    }
  `,
})
export class ProveModeDialogComponent {
  private readonly proveModeService = inject(ProveModeService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly appConfirm = inject(AppConfirmService);
  private readonly appToast = inject(AppToastService);

  readonly open = input<boolean>(false);
  readonly milestoneId = input<string | null>(null);
  readonly milestoneTitle = input<string>('');
  /** Needed to propose a remedial REVISION block into this roadmap's schedule. */
  readonly roadmapId = input<string | null>(null);

  readonly minAnswerChars = PROVE_MIN_ANSWER_CHARS;

  readonly closeModal = output<void>();
  readonly proofSubmitted = output<MilestoneProofResponseDTO>();

  readonly phase = signal<ProvePhase>('idle');
  readonly proofId = signal<string | null>(null);
  readonly questions = signal<readonly ParsedProofQuestion[]>([]);
  readonly answersByQuestionId = signal<Record<string, string>>({});
  readonly confidencePercent = signal<number>(70);
  readonly result = signal<ProofResultView | null>(null);
  readonly noticeBanner = signal<ProveBannerState | null>(null);
  readonly lastFailedAction = signal<RetryAction>(null);
  readonly revisionState = signal<RevisionState>('none');
  readonly revisionSlot = signal<RevisionSlotView | null>(null);
  /** Wall-clock "now" refreshed every 30 s; lock state is derived from absolute timestamps. */
  private readonly nowMs = signal<number>(Date.now());
  readonly retakeLocked = computed<boolean>(() =>
    isRetakeLocked(this.result()?.next_attempt_allowed_at, this.nowMs())
  );

  readonly hasAnyAnswer = computed<boolean>(() => {
    const map = this.answersByQuestionId();
    return Object.values(map).some((v) => v.trim().length > 0);
  });

  private activeSub?: Subscription;

  constructor() {
    const clock = setInterval(() => this.nowMs.set(Date.now()), 30_000);
    this.destroyRef.onDestroy(() => {
      clearInterval(clock);
      this.cancelActiveRequest();
    });

    effect(() => {
      const isOpen = this.open();
      const mId = this.milestoneId();
      if (isOpen && mId) {
        this.loadLatestProof(mId);
      } else if (!isOpen) {
        this.cancelActiveRequest();
      }
    });
  }

  async onClose(): Promise<void> {
    if (this.phase() === 'answering' && this.hasAnyAnswer()) {
      const confirmed = await this.appConfirm.confirmDiscardUnsaved(
        'Bài kiểm tra đang làm dở sẽ không được lưu nếu bạn đóng ngay bây giờ.'
      );
      if (!confirmed) {
        return;
      }
    }
    this.cancelActiveRequest();
    this.closeModal.emit();
  }

  onAnswerChange(questionId: string, event: Event): void {
    const value = (event.target as HTMLTextAreaElement).value;
    this.answersByQuestionId.update((prev) => ({
      ...prev,
      [questionId]: value,
    }));
  }

  onConfidenceChange(event: Event): void {
    const raw = Number((event.target as HTMLInputElement).value);
    const clamped = Number.isFinite(raw) ? Math.max(0, Math.min(100, raw)) : 70;
    this.confidencePercent.set(clamped);
  }

  onRetry(): void {
    const action = this.lastFailedAction();
    const mId = this.milestoneId();
    if (!mId) {
      return;
    }
    if (action === 'loadLatest') {
      this.loadLatestProof(mId);
    } else if (action === 'generate') {
      this.onGenerateQuestions();
    } else if (action === 'submit') {
      this.onSubmitAnswers();
    }
  }

  onGenerateQuestions(): void {
    const mId = this.milestoneId();
    if (!mId) {
      return;
    }

    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.lastFailedAction.set(null);
    this.phase.set('generating');

    this.activeSub = this.proveModeService.generateProof(mId).subscribe({
      next: (res) => {
        const parsed = this.parseQuestions(res.questions);
        if (parsed.length === 0) {
          this.phase.set('idle');
          this.noticeBanner.set({
            severity: 'error',
            title: 'Không thể tải bài kiểm tra',
            message: 'Máy chủ không trả về câu hỏi hợp lệ. Vui lòng thử lại.',
          });
          this.lastFailedAction.set('generate');
          return;
        }
        this.proofId.set(res.proof_id);
        this.questions.set(parsed);
        this.answersByQuestionId.set({});
        this.confidencePercent.set(70);
        this.result.set(null);
        this.phase.set('answering');
      },
      error: (err: unknown) => {
        this.phase.set(this.result() ? 'result' : 'idle');
        const { code, details } = this.extractErrorPayload(err);
        const blocked = describeProveBlock(code, details);
        if (blocked) {
          // Business guardrail (incomplete tasks / cooldown / already proven): not a system error.
          this.noticeBanner.set(blocked);
          this.lastFailedAction.set(null);
          return;
        }
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message: 'Không thể tạo bộ câu hỏi kiểm tra kiến thức lúc này. Vui lòng thử lại sau.',
        });
        this.lastFailedAction.set('generate');
      },
    });
  }

  onSubmitAnswers(): void {
    const mId = this.milestoneId();
    const pId = this.proofId();
    if (!mId || !pId || !this.hasAnyAnswer()) {
      return;
    }

    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.lastFailedAction.set(null);
    this.phase.set('submitting');

    const answersMap = this.answersByQuestionId();
    const answers = this.questions().map((q) => ({
      question_id: q.id,
      answer: (answersMap[q.id] ?? '').trim(),
    }));
    const confidence = Math.round(this.confidencePercent()) / 100;

    this.activeSub = this.proveModeService
      .submitProof(mId, pId, { answers, confidence })
      .subscribe({
        next: (res) => {
          this.result.set({
            id: res.id,
            milestone_id: res.milestone_id,
            status: res.status,
            score: res.score,
            confidence: res.confidence,
            corrective_action: res.corrective_action,
            is_verified: res.is_verified,
            calibration_error: res.calibration_error ?? null,
            answer_evidence: this.parseAnswerEvidence(res.answer_evidence),
            question_feedback: res.question_feedback ?? [],
            mistake_summary: res.mistake_summary ?? [],
            next_attempt_allowed_at: res.next_attempt_allowed_at ?? null,
            remediation_available: res.remediation_available ?? false,
            attempt_no: res.attempt_no ?? 1,
          });
          this.revisionState.set('none');
          this.revisionSlot.set(null);
          this.phase.set('result');
          if (res.status === 'PASSED') {
            this.appToast.success(
              'Kiểm tra kiến thức đạt chuẩn',
              `Bạn đạt ${res.score}/100 điểm và đã mở khóa xác thực cho chặng này.`
            );
          } else {
            this.appToast.info(
              'Đã hoàn thành chấm điểm kiểm tra kiến thức',
              `Điểm của bạn là ${res.score}/100. Hãy xem gợi ý ôn tập chi tiết bên dưới.`
            );
          }
          this.proofSubmitted.emit(res);
        },
        error: (err: unknown) => {
          const { status, code, detail } = this.extractErrorPayload(err);
          if (status === 409 || code === 'PROOF_ALREADY_GRADED') {
            this.loadLatestProof(mId);
            return;
          }
          this.phase.set('answering');
          if (status === 503 || code === 'AI_GRADING_UNAVAILABLE') {
            this.noticeBanner.set({
              severity: 'error',
              title: 'Không thể tải bài kiểm tra',
              message:
                detail ??
                'Hệ thống chấm điểm AI tạm thời gián đoạn. Câu trả lời của bạn vẫn được giữ nguyên, vui lòng bấm thử chấm lại.',
            });
          } else if (status === 429 || code === 'QUOTA_EXHAUSTED') {
            this.noticeBanner.set({
              severity: 'warn',
              title: 'Đã hết lượt AI trong tháng',
              message:
                detail ??
                'Bạn đã hết hạn mức lượt gọi AI trong tháng. Câu trả lời của bạn vẫn được giữ nguyên.',
            });
          } else {
            this.noticeBanner.set({
              severity: 'error',
              title: 'Không thể tải bài kiểm tra',
              message:
                detail ??
                'Không thể nộp bài kiểm tra kiến thức. Câu trả lời của bạn vẫn được giữ nguyên, vui lòng bấm thử chấm lại.',
            });
          }
          this.lastFailedAction.set('submit');
        },
      });
  }

  isAnswerTooShort(questionId: string): boolean {
    const value = (this.answersByQuestionId()[questionId] ?? '').trim();
    return value.length > 0 && value.length < PROVE_MIN_ANSWER_CHARS;
  }

  mistakeText(code: string | null | undefined): string {
    return mistakeLabel(code);
  }

  roleText(role: string | null | undefined): string {
    return roleLabel(role);
  }

  formatTime(iso: string | null | undefined): string {
    return formatLocalDateTime(iso);
  }

  onProposeRevision(): void {
    const roadmapId = this.roadmapId();
    const proof = this.result();
    if (!roadmapId || !proof) {
      return;
    }
    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.revisionState.set('proposing');
    this.activeSub = this.proveModeService.proposeRevision(roadmapId, proof.id).subscribe({
      next: (proposal) => {
        const slot = toRevisionSlotView(proposal);
        this.revisionSlot.set(slot);
        this.revisionState.set(slot ? 'proposed' : 'none');
      },
      error: (err: unknown) => {
        const { detail } = this.extractErrorPayload(err);
        this.revisionState.set('none');
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message: detail ?? 'Không thể đề xuất buổi ôn tập lúc này. Vui lòng thử lại.',
        });
      },
    });
  }

  onApplyRevision(): void {
    const roadmapId = this.roadmapId();
    const slot = this.revisionSlot();
    if (!roadmapId || !slot) {
      return;
    }
    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.revisionState.set('applying');
    this.activeSub = this.proveModeService.applyRevision(roadmapId, slot.proposalId).subscribe({
      next: () => {
        this.revisionState.set('applied');
        this.appToast.success(
          'Đã thêm buổi ôn tập',
          `${slot.title} lúc ${formatLocalDateTime(slot.startIso)}.`
        );
      },
      error: (err: unknown) => {
        const { detail } = this.extractErrorPayload(err);
        this.revisionState.set('none');
        this.revisionSlot.set(null);
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message:
            detail ?? 'Không thể thêm buổi ôn vào lịch. Hãy đề xuất lại khung giờ khác.',
        });
      },
    });
  }

  private loadLatestProof(milestoneId: string): void {
    this.cancelActiveRequest();
    this.noticeBanner.set(null);
    this.lastFailedAction.set(null);
    this.phase.set('loading');

    this.activeSub = this.proveModeService.getLatestProof(milestoneId).subscribe({
      next: (latest) => {
        this.applyLatestProofState(latest);
      },
      error: () => {
        this.phase.set('idle');
        this.noticeBanner.set({
          severity: 'error',
          title: 'Không thể tải bài kiểm tra',
          message:
            'Không thể tải lịch sử kiểm tra kiến thức của chặng học này. Vui lòng thử lại.',
        });
        this.lastFailedAction.set('loadLatest');
      },
    });
  }

  private applyLatestProofState(latest: LatestMilestoneProofResponseDTO | null): void {
    if (!latest) {
      this.proofId.set(null);
      this.questions.set([]);
      this.answersByQuestionId.set({});
      this.result.set(null);
      this.phase.set('idle');
      return;
    }

    if (latest.status === 'READY' && latest.score == null) {
      const parsed = this.parseQuestions(latest.questions);
      this.proofId.set(latest.id);
      this.questions.set(parsed);
      this.answersByQuestionId.set({});
      this.confidencePercent.set(
        latest.confidence != null ? Math.round(latest.confidence * 100) : 70
      );
      this.result.set(null);
      this.phase.set(parsed.length > 0 ? 'answering' : 'idle');
      return;
    }

    this.proofId.set(latest.id);
    this.questions.set(this.parseQuestions(latest.questions));
    this.result.set({
      id: latest.id,
      milestone_id: latest.milestone_id,
      status: latest.status,
      score: latest.score ?? 0,
      confidence: latest.confidence ?? 0,
      corrective_action: latest.corrective_action ?? null,
      is_verified: latest.is_verified,
      calibration_error: latest.calibration_error ?? null,
      answer_evidence: this.parseAnswerEvidence(latest.answer_evidence),
      question_feedback: latest.question_feedback ?? [],
      mistake_summary: latest.mistake_summary ?? [],
      next_attempt_allowed_at: latest.next_attempt_allowed_at ?? null,
      remediation_available: latest.remediation_available ?? false,
      attempt_no: latest.attempt_no ?? 1,
    });
    this.phase.set('result');
  }

  private parseQuestions(
    raw: readonly Record<string, unknown>[] | undefined
  ): readonly ParsedProofQuestion[] {
    if (!Array.isArray(raw)) {
      return [];
    }
    return raw
      .map((item, idx) => {
        const id = typeof item['id'] === 'string' && item['id'].trim() ? item['id'] : `q${idx + 1}`;
        const promptRaw = item['prompt'] ?? item['question'] ?? item['text'];
        const prompt = typeof promptRaw === 'string' ? promptRaw.trim() : '';
        const topic = typeof item['topic'] === 'string' ? item['topic'] : undefined;
        return { id, prompt, topic };
      })
      .filter((q) => q.prompt.length > 0);
  }

  private parseAnswerEvidence(
    raw: readonly Record<string, unknown>[] | undefined
  ): readonly ParsedAnswerEvidence[] {
    if (!Array.isArray(raw)) {
      return [];
    }
    return raw.map((item, idx) => ({
      question_id:
        typeof item['question_id'] === 'string' && item['question_id'].trim()
          ? item['question_id']
          : `q${idx + 1}`,
      evidence:
        typeof item['evidence'] === 'string'
          ? item['evidence']
          : typeof item['feedback'] === 'string'
            ? item['feedback']
            : 'Đã ghi nhận câu trả lời.',
      is_addressed: Boolean(item['is_addressed']),
    }));
  }

  private extractErrorPayload(err: unknown): {
    status?: number;
    code?: string;
    detail?: string;
    details?: { retry_at?: string | null; incomplete_task_titles?: readonly string[] };
  } {
    if (typeof err !== 'object' || err === null) {
      return {};
    }
    const status =
      'status' in err && typeof (err as { status?: unknown }).status === 'number'
        ? (err as { status: number }).status
        : undefined;
    const body = 'error' in err ? (err as { error?: unknown }).error : undefined;
    if (typeof body !== 'object' || body === null) {
      return { status };
    }
    const code =
      'code' in body && typeof (body as { code?: unknown }).code === 'string'
        ? (body as { code: string }).code
        : undefined;
    const detail =
      'detail' in body && typeof (body as { detail?: unknown }).detail === 'string'
        ? (body as { detail: string }).detail
        : undefined;
    const rawDetails = 'details' in body ? (body as { details?: unknown }).details : undefined;
    const details =
      typeof rawDetails === 'object' && rawDetails !== null
        ? (rawDetails as { retry_at?: string | null; incomplete_task_titles?: readonly string[] })
        : undefined;
    return { status, code, detail, details };
  }

  private cancelActiveRequest(): void {
    this.activeSub?.unsubscribe();
    this.activeSub = undefined;
  }
}
