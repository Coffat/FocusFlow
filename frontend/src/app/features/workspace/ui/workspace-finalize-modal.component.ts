import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  ChevronDown,
  Clock,
  Loader2,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Sparkles,
  StickyNote,
} from 'lucide-angular';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import { evaluateTakeawayCheck } from '../../../core/services/workspace-session.service';
import { FfDialogComponent } from '../../../shared/ui/ff-dialog/ff-dialog.component';
import {
  FinalizeSessionRequest,
  StickyNoteItem,
  TaskResponse,
  TimeSufficiency,
} from '../models/workspace.model';

const CONFIDENCE_LABELS: Readonly<Record<number, string>> = {
  1: 'Chưa hiểu rõ',
  2: 'Còn mơ hồ',
  3: 'Hiểu cơ bản',
  4: 'Khá vững',
  5: 'Nắm chắc',
};

const DIFFICULTY_LABELS: Readonly<Record<number, string>> = {
  1: 'Rất dễ',
  2: 'Dễ',
  3: 'Vừa sức',
  4: 'Khá khó',
  5: 'Rất khó',
};

const FOCUS_LEVEL_LABELS: Readonly<Record<number, string>> = {
  1: 'Phân tâm',
  2: 'Hơi xao nhãng',
  3: 'Bình thường',
  4: 'Khá tập trung',
  5: 'Nhập tâm',
};

const TIME_SUFFICIENCY_LABELS: Readonly<Record<TimeSufficiency, string>> = {
  TOO_SHORT: 'Quá ngắn',
  JUST_RIGHT: 'Vừa đủ',
  TOO_LONG: 'Quá dài',
};

@Component({
  selector: 'ff-workspace-finalize-modal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, LucideAngularModule, FfDialogComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertCircle,
        Check,
        CheckCircle2,
        ChevronDown,
        Clock,
        Loader2,
        Sparkles,
        StickyNote,
      }),
    },
  ],
  template: `
    <ff-dialog
      [visible]="isOpen()"
      size="md"
      [title]="dialogTitle()"
      titleId="finalize-dialog-title"
      dialogTestId="finalize-session-dialog"
      [closeAriaLabel]="closeDialogAriaLabel()"
      [showCloseButton]="!isSubmitting()"
      [dismissableMask]="!isSubmitting()"
      [closeOnEscape]="!isSubmitting()"
      (closeRequested)="onRequestClose()"
    >
      <div ffDialogHeaderMeta class="flex flex-wrap items-center gap-2 ff-tabular">
        <span
          class="inline-flex items-center gap-1.5 rounded-full border border-[var(--hairline)] bg-[var(--surface-container-low)] px-2.5 py-1 text-xs font-medium text-[var(--on-surface-variant)]"
        >
          <lucide-icon name="clock" [size]="13" aria-hidden="true" />
          <span>Thời gian thực tế: {{ elapsedMinutes() }} phút</span>
        </span>

        @if (focusScore() !== null) {
          <span
            class="inline-flex items-center gap-1.5 rounded-full border border-[var(--primary)]/15 bg-[var(--primary-soft)] px-2.5 py-1 text-xs font-medium text-[var(--primary)]"
          >
            <lucide-icon name="sparkles" [size]="13" aria-hidden="true" />
            <span>Tập trung {{ focusScore() }}/100</span>
          </span>
        }

        @if (earlyStop()) {
          <span
            data-testid="early-stop-pill"
            class="inline-flex items-center gap-1.5 rounded-full border border-[var(--warning)]/20 bg-[var(--warning-soft)] px-2.5 py-1 text-xs font-medium text-[var(--warning)]"
          >
            <lucide-icon name="alert-circle" [size]="13" aria-hidden="true" />
            <span>Dừng sớm · Tiến độ vẫn được lưu</span>
          </span>
        }
      </div>

      <div class="space-y-6">
        <!-- API Error Alert -->
        @if (errorMessage(); as errMsg) {
          <div
            role="alert"
            data-testid="finalize-error-alert"
            class="flex items-start gap-2.5 rounded-xl border border-[var(--error)]/25 bg-[var(--error-soft)] px-3.5 py-3 text-[13px] leading-snug text-[var(--error)]"
          >
            <lucide-icon name="alert-circle" [size]="16" class="mt-0.5 shrink-0" aria-hidden="true" />
            <span class="min-w-0 flex-1">{{ errMsg }}</span>
          </div>
        }

        <!-- Section 1: Completed Tasks -->
        @if (activeSessionTasks().length > 0) {
          <section class="space-y-2.5" aria-labelledby="finalize-tasks-heading">
            <div class="flex items-center justify-between gap-2">
              <span
                id="finalize-tasks-heading"
                class="text-[13px] font-medium text-[var(--on-surface)]"
              >
                Nhiệm vụ đã hoàn thành
              </span>
              <span
                data-testid="completed-tasks-count"
                class="ff-tabular inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium"
                [class]="
                  completedTaskIds().length > 0
                    ? 'bg-[var(--primary-soft)] text-[var(--primary)]'
                    : 'bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]'
                "
              >
                {{ completedTaskIds().length }}/{{ activeSessionTasks().length }} đã xong
              </span>
            </div>

            <div class="space-y-2">
              @for (task of activeSessionTasks(); track task.id) {
                @let isChecked = completedTaskIds().includes(task.id);
                <label
                  class="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl border px-3.5 py-2.5 transition-[background-color,border-color] duration-150"
                  [class]="
                    isChecked
                      ? 'border-[var(--primary)]/30 bg-[var(--primary-soft)]'
                      : 'border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] hover:border-[var(--outline)]/55 hover:bg-[var(--surface-container-low)]/45'
                  "
                >
                  <span class="relative inline-flex h-5 w-5 shrink-0 items-center justify-center">
                    <input
                      type="checkbox"
                      [checked]="isChecked"
                      (change)="toggleCompletedTask(task.id)"
                      class="peer h-5 w-5 cursor-pointer appearance-none rounded-md border transition-[background-color,border-color] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                      [class]="
                        isChecked
                          ? 'border-[var(--primary)] bg-[var(--primary)]'
                          : 'border-[var(--outline)]/55 bg-[var(--surface-container-lowest)]'
                      "
                    />
                    @if (isChecked) {
                      <lucide-icon
                        name="check"
                        [size]="13"
                        [strokeWidth]="2.5"
                        class="pointer-events-none absolute text-[var(--on-primary)]"
                        aria-hidden="true"
                      />
                    }
                  </span>
                  <span class="min-w-0 flex-1 text-sm font-medium leading-snug text-[var(--on-surface)] break-words">
                    {{ task.title }}
                  </span>
                </label>
              }
            </div>
          </section>
        }

        <!-- Section 2: Key Takeaway -->
        <section class="space-y-2.5">
          <div class="space-y-1">
            <div class="flex items-center justify-between gap-2">
              <label
                for="finalize-takeaway-input"
                class="text-[13px] font-medium text-[var(--on-surface)]"
              >
                Ghi chú rút ra
              </label>
              <span
                class="inline-flex items-center rounded-full border border-[var(--hairline)] bg-[var(--surface-container-low)] px-2 py-0.5 text-xs font-medium text-[var(--on-surface-variant)]"
              >
                Bắt buộc
              </span>
            </div>

            <p
              id="finalize-takeaway-hint"
              data-testid="takeaway-requirement"
              class="m-0 text-xs leading-relaxed text-[var(--on-surface-variant)]"
            >
              Viết điều bạn vừa học được, <strong class="font-semibold text-[var(--on-surface)]">ít nhất 30 ký tự và 6 từ khác nhau</strong>.
              Có ghi chú thì phiên mới được tính là kết thúc.
            </p>
          </div>

          @if (usableStickyNotes().length > 0) {
            <div class="space-y-1.5">
              <span class="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--on-surface-variant)]">
                <lucide-icon name="sticky-note" [size]="13" aria-hidden="true" />
                <span>Chèn nhanh từ ghi chú:</span>
              </span>
              <div class="flex flex-wrap gap-1.5">
                @for (note of usableStickyNotes(); track note.id) {
                  <button
                    type="button"
                    (click)="appendStickyNote(note)"
                    [title]="note.content"
                    class="inline-flex min-h-11 max-w-[220px] cursor-pointer items-center truncate rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-1 text-xs font-medium text-[var(--on-surface)] transition-[border-color,background-color,color] duration-150 hover:border-[var(--primary)]/50 hover:bg-[var(--primary-soft)] hover:text-[var(--primary)] active:bg-[var(--primary-soft)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)] sm:min-h-9"
                  >
                    + {{ noteChipLabel(note) }}
                  </button>
                }
              </div>
            </div>
          }

          <textarea
            id="finalize-takeaway-input"
            data-testid="finalize-takeaway-textarea"
            rows="3"
            [attr.aria-describedby]="takeawayDescribedBy()"
            [attr.aria-invalid]="hasTakeawayFormatError() ? 'true' : null"
            [ngModel]="takeaway()"
            (ngModelChange)="takeaway.set($event)"
            placeholder="Ví dụ: Đã phân biệt được khi nào nên dùng B-Tree Index thay vì Sequential Scan để tối ưu truy vấn lọc dữ liệu..."
            class="w-full rounded-xl border bg-[var(--surface-container-lowest)] px-3.5 py-3 text-sm leading-relaxed text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)]/65 transition-[border-color,box-shadow] duration-150 focus:outline-none focus:ring-3"
            [class]="
              hasTakeawayFormatError()
                ? 'border-[var(--error)]/60 focus:border-[var(--error)] focus:ring-[var(--error)]/15'
                : takeawayCheck().isValid
                  ? 'border-[var(--primary)]/45 focus:border-[var(--primary)] focus:ring-[var(--primary)]/12'
                  : 'border-[var(--outline-variant)] focus:border-[var(--primary)] focus:ring-[var(--primary)]/12'
            "
          ></textarea>

          <!-- Progress & Validation Row -->
          <div class="space-y-1.5" aria-live="polite">
            <div class="h-1 w-full overflow-hidden rounded-full bg-[var(--surface-container)]">
              <div
                class="h-full rounded-full transition-[width,background-color] duration-200"
                [style.width.%]="takeawayProgressPercent()"
                [style.background-color]="
                  hasTakeawayFormatError() ? 'var(--error)' : 'var(--primary)'
                "
              ></div>
            </div>

            <div class="flex flex-wrap items-center justify-between gap-2 text-xs ff-tabular">
              @if (takeawayCheck().isValid) {
                <span
                  data-testid="takeaway-valid-status"
                  class="inline-flex items-center gap-1.5 font-medium text-[var(--primary)]"
                >
                  <lucide-icon name="check-circle-2" [size]="14" aria-hidden="true" />
                  <span>Đạt yêu cầu lưu ghi chú</span>
                </span>
                <span class="text-[var(--on-surface-variant)]">
                  {{ takeawayCheck().charCount }} ký tự · {{ takeawayCheck().distinctWordCount }} từ
                </span>
              } @else if (takeaway().trim().length > 0 && !takeawayCheck().hasNoRepeatedChars) {
                <span
                  id="finalize-takeaway-error"
                  data-testid="takeaway-error-status"
                  class="inline-flex items-center gap-1.5 font-medium text-[var(--error)]"
                >
                  <lucide-icon name="alert-circle" [size]="14" aria-hidden="true" />
                  <span>Tránh lặp lại cùng một ký tự liên tiếp.</span>
                </span>
                <span class="text-[var(--on-surface-variant)]">
                  {{ takeawayCheck().charCount }}/30 ký tự · {{ takeawayCheck().distinctWordCount }}/6 từ khác nhau
                </span>
              } @else if (takeaway().trim().length > 0 && !takeawayCheck().hasAlpha) {
                <span
                  id="finalize-takeaway-error"
                  data-testid="takeaway-error-status"
                  class="inline-flex items-center gap-1.5 font-medium text-[var(--error)]"
                >
                  <lucide-icon name="alert-circle" [size]="14" aria-hidden="true" />
                  <span>Cần chứa từ ngữ có nghĩa.</span>
                </span>
                <span class="text-[var(--on-surface-variant)]">
                  {{ takeawayCheck().charCount }}/30 ký tự · {{ takeawayCheck().distinctWordCount }}/6 từ khác nhau
                </span>
              } @else {
                <span
                  data-testid="takeaway-progress-hint"
                  class="text-[var(--on-surface-variant)]"
                >
                  {{ takeawayProgressHint() }}
                </span>
                <span class="text-[var(--on-surface-variant)]">
                  {{ takeawayCheck().charCount }}/30 ký tự · {{ takeawayCheck().distinctWordCount }}/6 từ khác nhau
                </span>
              }
            </div>
          </div>
        </section>

        <!-- Section 3: Self Confidence -->
        <section class="space-y-2.5" aria-labelledby="finalize-confidence-heading">
          <div class="flex items-center justify-between gap-2">
            <span
              id="finalize-confidence-heading"
              class="text-[13px] font-medium text-[var(--on-surface)]"
            >
              Mức độ tự tin nắm bài
            </span>
            <span
              data-testid="confidence-meaning-badge"
              class="ff-tabular inline-flex items-center rounded-full bg-[var(--primary-soft)] px-2.5 py-0.5 text-xs font-medium text-[var(--primary)]"
            >
              {{ selfConfidence() }} · {{ confidenceLabel() }}
            </span>
          </div>

          <div class="space-y-1.5">
            <div
              role="radiogroup"
              aria-label="Mức độ tự tin nắm bài"
              (keydown)="onScaleKeydown($event, selfConfidence(), setSelfConfidence)"
              class="grid grid-cols-5 gap-1 rounded-xl border border-[var(--hairline)] bg-[var(--surface-container-low)] p-1"
            >
              @for (score of ratingScale; track score) {
                @let selected = selfConfidence() === score;
                <button
                  type="button"
                  role="radio"
                  [attr.tabindex]="selected ? 0 : -1"
                  [attr.aria-checked]="selected"
                  [attr.aria-label]="score + ' — ' + confidenceLabels[score]"
                  [attr.data-testid]="'confidence-option-' + score"
                  (click)="selfConfidence.set(score)"
                  class="ff-tabular h-11 cursor-pointer rounded-lg text-[13px] font-semibold transition-[background-color,color,box-shadow] duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--ring)]"
                  [class]="
                    selected
                      ? 'bg-[var(--primary)] text-[var(--on-primary)] shadow-xs'
                      : 'text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-lowest)]/75 hover:text-[var(--on-surface)] active:bg-[var(--surface-container-lowest)]'
                  "
                >
                  {{ score }}
                </button>
              }
            </div>

            <div class="flex items-center justify-between px-1 text-xs text-[var(--on-surface-variant)]">
              <span>Chưa chắc</span>
              <span>Nắm chắc</span>
            </div>
          </div>
        </section>

        <!-- Section 4: Session Reflection (Progressive Disclosure — collapsed by default) -->
        <section
          class="overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
          aria-label="Cảm nhận phiên học"
        >
          <button
            type="button"
            data-testid="toggle-checkin-btn"
            [attr.aria-expanded]="checkInExpanded()"
            aria-controls="finalize-checkin-panel"
            (click)="toggleCheckInExpanded()"
            class="flex min-h-12 w-full cursor-pointer items-center justify-between gap-3 px-4 py-3 text-left transition-colors duration-150 hover:bg-[var(--surface-container-low)]/60 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[var(--ring)]"
          >
            <div class="min-w-0 flex-1">
              <span class="block text-[13px] font-medium text-[var(--on-surface)]">
                Cảm nhận phiên học
              </span>
              <span
                data-testid="checkin-summary-text"
                class="ff-tabular mt-0.5 block truncate text-xs text-[var(--on-surface-variant)]"
              >
                {{ checkInSummaryText() }}
              </span>
            </div>

            <span class="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-[var(--primary)]">
              <span>{{ checkInExpanded() ? 'Thu gọn' : 'Chỉnh sửa' }}</span>
              <lucide-icon
                name="chevron-down"
                [size]="15"
                class="transition-transform duration-150"
                [class.rotate-180]="checkInExpanded()"
                aria-hidden="true"
              />
            </span>
          </button>

          @if (checkInExpanded()) {
            <div
              id="finalize-checkin-panel"
              data-testid="finalize-checkin-panel"
              class="space-y-5 border-t border-[var(--hairline)] bg-[var(--surface)]/55 px-4 py-4"
            >
              <!-- Time Sufficiency -->
              <div class="space-y-2">
                <span class="block text-[13px] font-medium text-[var(--on-surface)]">
                  Thời lượng phiên học
                </span>
                <div
                  role="radiogroup"
                  aria-label="Thời lượng phiên học"
                  (keydown)="onTimeSufficiencyKeydown($event)"
                  class="grid grid-cols-3 gap-1 rounded-xl border border-[var(--hairline)] bg-[var(--surface-container-low)] p-1"
                >
                  @for (opt of timeSufficiencyOptions; track opt.value) {
                    @let selected = checkinTimeSufficiency() === opt.value;
                    <button
                      type="button"
                      role="radio"
                      [attr.tabindex]="selected ? 0 : -1"
                      [attr.aria-checked]="selected"
                      [attr.data-testid]="'time-sufficiency-' + opt.value"
                      (click)="checkinTimeSufficiency.set(opt.value)"
                      class="h-11 cursor-pointer rounded-lg px-2 text-xs font-medium transition-[background-color,color,box-shadow] duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--ring)]"
                      [class]="
                        selected
                          ? 'bg-[var(--primary)] text-[var(--on-primary)] shadow-xs'
                          : 'text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-lowest)]/75 hover:text-[var(--on-surface)] active:bg-[var(--surface-container-lowest)]'
                      "
                    >
                      {{ opt.label }}
                    </button>
                  }
                </div>
              </div>

              <!-- Perceived Difficulty -->
              <div class="space-y-2">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[13px] font-medium text-[var(--on-surface)]">
                    Độ khó cảm nhận
                  </span>
                  <span
                    data-testid="difficulty-meaning-badge"
                    class="ff-tabular inline-flex items-center rounded-full bg-[var(--primary-soft)] px-2.5 py-0.5 text-xs font-medium text-[var(--primary)]"
                  >
                    {{ checkinDifficulty() }} · {{ difficultyLabel() }}
                  </span>
                </div>

                <div class="space-y-1.5">
                  <div
                    role="radiogroup"
                    aria-label="Độ khó cảm nhận"
                    (keydown)="onScaleKeydown($event, checkinDifficulty(), setDifficulty)"
                    class="grid grid-cols-5 gap-1 rounded-xl border border-[var(--hairline)] bg-[var(--surface-container-low)] p-1"
                  >
                    @for (lvl of ratingScale; track lvl) {
                      @let selected = checkinDifficulty() === lvl;
                      <button
                        type="button"
                        role="radio"
                        [attr.tabindex]="selected ? 0 : -1"
                        [attr.aria-checked]="selected"
                        [attr.aria-label]="lvl + ' — ' + difficultyLabels[lvl]"
                        [attr.data-testid]="'difficulty-option-' + lvl"
                        (click)="checkinDifficulty.set(lvl)"
                        class="ff-tabular h-11 cursor-pointer rounded-lg text-[13px] font-semibold transition-[background-color,color,box-shadow] duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--ring)]"
                        [class]="
                          selected
                            ? 'bg-[var(--primary)] text-[var(--on-primary)] shadow-xs'
                            : 'text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-lowest)]/75 hover:text-[var(--on-surface)] active:bg-[var(--surface-container-lowest)]'
                        "
                      >
                        {{ lvl }}
                      </button>
                    }
                  </div>

                  <div class="flex items-center justify-between px-1 text-xs text-[var(--on-surface-variant)]">
                    <span>Rất dễ</span>
                    <span>Rất khó</span>
                  </div>
                </div>
              </div>

              <!-- Focus Level -->
              <div class="space-y-2">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[13px] font-medium text-[var(--on-surface)]">
                    Mức độ tập trung
                  </span>
                  <span
                    data-testid="focus-meaning-badge"
                    class="ff-tabular inline-flex items-center rounded-full bg-[var(--primary-soft)] px-2.5 py-0.5 text-xs font-medium text-[var(--primary)]"
                  >
                    {{ checkinFocusLevel() }} · {{ focusLevelLabel() }}
                  </span>
                </div>

                <div class="space-y-1.5">
                  <div
                    role="radiogroup"
                    aria-label="Mức độ tập trung"
                    (keydown)="onScaleKeydown($event, checkinFocusLevel(), setFocusLevel)"
                    class="grid grid-cols-5 gap-1 rounded-xl border border-[var(--hairline)] bg-[var(--surface-container-low)] p-1"
                  >
                    @for (lvl of ratingScale; track lvl) {
                      @let selected = checkinFocusLevel() === lvl;
                      <button
                        type="button"
                        role="radio"
                        [attr.tabindex]="selected ? 0 : -1"
                        [attr.aria-checked]="selected"
                        [attr.aria-label]="lvl + ' — ' + focusLevelLabels[lvl]"
                        [attr.data-testid]="'focus-option-' + lvl"
                        (click)="checkinFocusLevel.set(lvl)"
                        class="ff-tabular h-11 cursor-pointer rounded-lg text-[13px] font-semibold transition-[background-color,color,box-shadow] duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-[var(--ring)]"
                        [class]="
                          selected
                            ? 'bg-[var(--primary)] text-[var(--on-primary)] shadow-xs'
                            : 'text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-lowest)]/75 hover:text-[var(--on-surface)] active:bg-[var(--surface-container-lowest)]'
                        "
                      >
                        {{ lvl }}
                      </button>
                    }
                  </div>

                  <div class="flex items-center justify-between px-1 text-xs text-[var(--on-surface-variant)]">
                    <span>Phân tâm</span>
                    <span>Nhập tâm</span>
                  </div>
                </div>
              </div>
            </div>
          }
        </section>
      </div>

      <!-- Sticky Footer -->
      <div ffDialogFooter class="space-y-3">
        @if (earlyStop()) {
          <label
            class="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl border border-[var(--warning)]/25 bg-[var(--warning-soft)] px-3.5 py-2 text-xs leading-snug text-[var(--on-surface)] transition-colors duration-150 hover:border-[var(--warning)]/45"
          >
            <span class="relative inline-flex h-5 w-5 shrink-0 items-center justify-center">
              <input
                type="checkbox"
                data-testid="confirm-early-stop-checkbox"
                [checked]="earlyStopConfirmed()"
                #confirmEarlyStop
                (change)="earlyStopConfirmed.set(confirmEarlyStop.checked)"
                class="h-5 w-5 cursor-pointer appearance-none rounded-md border transition-[background-color,border-color] duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)]"
                [class]="
                  earlyStopConfirmed()
                    ? 'border-[var(--primary)] bg-[var(--primary)]'
                    : 'border-[var(--warning)]/60 bg-[var(--surface-container-lowest)]'
                "
              />
              @if (earlyStopConfirmed()) {
                <lucide-icon
                  name="check"
                  [size]="13"
                  [strokeWidth]="2.5"
                  class="pointer-events-none absolute text-[var(--on-primary)]"
                  aria-hidden="true"
                />
              }
            </span>
            <span class="min-w-0 flex-1 font-medium">
              Tôi xác nhận dừng sớm và lưu tiến độ đến hiện tại.
            </span>
          </label>
        }

        <p id="finalize-exit-hint" class="text-xs leading-relaxed text-[var(--on-surface-variant)]">
          Chưa muốn viết ghi chú? Bạn có thể thoát phiên. Phiên chưa kết thúc nên chưa được tính.
        </p>
        <div class="flex flex-col-reverse gap-2.5 sm:flex-row sm:items-center sm:justify-end">
          <button
            type="button"
            data-testid="exit-session-btn"
            aria-describedby="finalize-exit-hint"
            [disabled]="isSubmitting()"
            (click)="onRequestExit()"
            class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-xl px-3 text-[13px] font-medium text-[var(--on-surface-variant)] transition-colors duration-150 hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-45 sm:mr-auto"
          >
            Thoát phiên
          </button>
          <button
            type="button"
            data-testid="finalize-cancel-btn"
            [disabled]="isSubmitting()"
            (click)="onRequestClose()"
            class="inline-flex min-h-11 cursor-pointer items-center justify-center rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 text-[13px] font-medium text-[var(--on-surface)] transition-[background-color,border-color,opacity] duration-150 hover:border-[var(--outline)]/65 hover:bg-[var(--surface-container-low)] active:bg-[var(--surface-container)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-45"
          >
            Tiếp tục học
          </button>

          <button
            type="button"
            data-testid="submit-finalize-btn"
            [disabled]="!canSubmit()"
            (click)="onSubmit()"
            class="inline-flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-xl bg-[var(--primary)] px-5 text-[13px] font-medium text-[var(--on-primary)] transition-[background-color,opacity] duration-150 hover:bg-[var(--primary-container)] active:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ring)] disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:bg-[var(--primary)]"
          >
            @if (isSubmitting()) {
              <lucide-icon name="loader-2" [size]="15" class="animate-spin" aria-hidden="true" />
              <span>Đang lưu...</span>
            } @else {
              <span>{{ earlyStop() ? 'Lưu & kết thúc sớm' : 'Hoàn tất phiên học' }}</span>
            }
          </button>
        </div>
      </div>
    </ff-dialog>
  `,
})
export class WorkspaceFinalizeModalComponent {
  private readonly appConfirm = inject(AppConfirmService);
  private confirmingClose = false;

  readonly isOpen = input.required<boolean>();
  readonly earlyStop = input.required<boolean>();
  readonly activeSessionTasks = input.required<TaskResponse[]>();
  readonly stickyNotes = input<StickyNoteItem[]>([]);
  readonly elapsedMinutes = input<number>(0);
  readonly focusScore = input<number | null>(null);
  readonly isSubmitting = input<boolean>(false);
  readonly errorMessage = input<string | null>(null);

  readonly closeModal = output<void>();
  readonly submitFinalize = output<FinalizeSessionRequest>();
  readonly exitSession = output<void>();

  readonly ratingScale = [1, 2, 3, 4, 5] as const;
  readonly confidenceLabels = CONFIDENCE_LABELS;
  readonly difficultyLabels = DIFFICULTY_LABELS;
  readonly focusLevelLabels = FOCUS_LEVEL_LABELS;
  readonly timeSufficiencyOptions: ReadonlyArray<{ value: TimeSufficiency; label: string }> = [
    { value: 'TOO_SHORT', label: 'Quá ngắn' },
    { value: 'JUST_RIGHT', label: 'Vừa đủ' },
    { value: 'TOO_LONG', label: 'Quá dài' },
  ];

  readonly earlyStopConfirmed = signal<boolean>(false);
  readonly completedTaskIds = signal<string[]>([]);
  readonly takeaway = signal<string>('');
  readonly selfConfidence = signal<number>(4);
  readonly checkinTimeSufficiency = signal<TimeSufficiency>('JUST_RIGHT');
  readonly checkinDifficulty = signal<number>(3);
  readonly checkinFocusLevel = signal<number>(4);
  readonly checkInExpanded = signal<boolean>(false);

  readonly dialogTitle = computed(() =>
    this.earlyStop() ? 'Kết thúc sớm phiên học' : 'Hoàn tất phiên học'
  );

  readonly closeDialogAriaLabel = computed(() =>
    this.earlyStop() ? 'Đóng hộp thoại kết thúc sớm phiên học' : 'Đóng hộp thoại hoàn tất phiên học'
  );

  readonly takeawayCheck = computed(() => evaluateTakeawayCheck(this.takeaway()));

  readonly hasTakeawayFormatError = computed(() => {
    const hasContent = this.takeaway().trim().length > 0;
    const check = this.takeawayCheck();
    return hasContent && (!check.hasAlpha || !check.hasNoRepeatedChars);
  });

  readonly takeawayDescribedBy = computed(() => {
    const baseHintId = 'finalize-takeaway-hint';
    return this.hasTakeawayFormatError() ? `${baseHintId} finalize-takeaway-error` : baseHintId;
  });

  readonly takeawayProgressPercent = computed(() => {
    const check = this.takeawayCheck();
    if (check.isValid) return 100;
    const charRatio = Math.min(1, check.charCount / 30);
    const wordRatio = Math.min(1, check.distinctWordCount / 6);
    return Math.round(((charRatio + wordRatio) / 2) * 100);
  });

  readonly takeawayProgressHint = computed(() => {
    const check = this.takeawayCheck();
    if (check.charCount === 0) {
      return 'Chưa có ghi chú';
    }
    const missingChars = Math.max(0, 30 - check.charCount);
    const missingWords = Math.max(0, 6 - check.distinctWordCount);
    if (missingChars > 0 && missingWords > 0) {
      return `Cần thêm ${missingChars} ký tự, ${missingWords} từ khác nhau`;
    }
    if (missingChars > 0) {
      return `Cần thêm ${missingChars} ký tự`;
    }
    if (missingWords > 0) {
      return `Cần thêm ${missingWords} từ khác nhau`;
    }
    return 'Cần thêm nội dung rõ nghĩa';
  });

  readonly confidenceLabel = computed(
    () => CONFIDENCE_LABELS[this.selfConfidence()] ?? ''
  );

  readonly difficultyLabel = computed(
    () => DIFFICULTY_LABELS[this.checkinDifficulty()] ?? ''
  );

  readonly focusLevelLabel = computed(
    () => FOCUS_LEVEL_LABELS[this.checkinFocusLevel()] ?? ''
  );

  readonly checkInSummaryText = computed(() => {
    const timeLabel = TIME_SUFFICIENCY_LABELS[this.checkinTimeSufficiency()];
    return `${timeLabel} · Độ khó ${this.checkinDifficulty()}/5 · Tập trung ${this.checkinFocusLevel()}/5`;
  });

  readonly usableStickyNotes = computed(() =>
    this.stickyNotes().filter((note) => note.content.trim().length > 0)
  );

  readonly canSubmit = computed(
    () =>
      !this.isSubmitting() &&
      (!this.earlyStop() || this.earlyStopConfirmed()) &&
      this.takeawayCheck().isValid
  );

  protected readonly setSelfConfidence = (val: number): void => this.selfConfidence.set(val);
  protected readonly setDifficulty = (val: number): void => this.checkinDifficulty.set(val);
  protected readonly setFocusLevel = (val: number): void => this.checkinFocusLevel.set(val);

  constructor() {
    effect(() => {
      const open = this.isOpen();
      const isEarly = this.earlyStop();
      if (open) {
        untracked(() => {
          const tasks = this.activeSessionTasks();
          this.earlyStopConfirmed.set(!isEarly);
          this.completedTaskIds.set(
            isEarly
              ? tasks.filter((t) => t.status === 'COMPLETED').map((t) => t.id)
              : tasks.map((t) => t.id)
          );
          this.takeaway.set('');
          this.selfConfidence.set(4);
          this.checkinTimeSufficiency.set('JUST_RIGHT');
          this.checkinDifficulty.set(3);
          this.checkinFocusLevel.set(4);
          this.checkInExpanded.set(false);
        });
      }
    });
  }

  toggleCheckInExpanded(): void {
    this.checkInExpanded.update((open) => !open);
  }

  onScaleKeydown(event: KeyboardEvent, current: number, setter: (value: number) => void): void {
    let next: number | null = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowUp') {
      next = Math.min(5, current + 1);
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') {
      next = Math.max(1, current - 1);
    } else if (event.key === 'Home') {
      next = 1;
    } else if (event.key === 'End') {
      next = 5;
    }
    if (next !== null) {
      event.preventDefault();
      setter(next);
      this.focusRadioAtIndex(event.currentTarget, next - 1);
    }
  }

  onTimeSufficiencyKeydown(event: KeyboardEvent): void {
    const options = this.timeSufficiencyOptions;
    const currentIndex = options.findIndex((opt) => opt.value === this.checkinTimeSufficiency());
    if (currentIndex === -1) return;

    let nextIndex: number | null = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      nextIndex = (currentIndex + 1) % options.length;
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      nextIndex = (currentIndex - 1 + options.length) % options.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = options.length - 1;
    }

    if (nextIndex !== null) {
      event.preventDefault();
      this.checkinTimeSufficiency.set(options[nextIndex].value);
      this.focusRadioAtIndex(event.currentTarget, nextIndex);
    }
  }

  private focusRadioAtIndex(groupTarget: EventTarget | null, index: number): void {
    if (!(groupTarget instanceof HTMLElement)) return;
    const radios = groupTarget.querySelectorAll<HTMLButtonElement>('[role="radio"]');
    radios.item(index)?.focus();
  }

  onRequestClose(): Promise<void> {
    return this.leaveDialog(() => this.closeModal.emit());
  }

  onRequestExit(): Promise<void> {
    return this.leaveDialog(() => this.exitSession.emit());
  }

  private async leaveDialog(leave: () => void): Promise<void> {
    if (this.isSubmitting() || this.confirmingClose) {
      return;
    }
    if (this.takeaway().trim().length > 0) {
      this.confirmingClose = true;
      try {
        const confirmed = await this.appConfirm.confirmDiscardUnsaved(
          'Ghi chú rút ra bạn vừa nhập chưa được lưu lại. Bạn có chắc muốn đóng mà không hoàn tất phiên học không?'
        );
        if (!confirmed) {
          return;
        }
      } finally {
        this.confirmingClose = false;
      }
    }
    leave();
  }

  toggleCompletedTask(taskId: string): void {
    this.completedTaskIds.update((ids) =>
      ids.includes(taskId) ? ids.filter((id) => id !== taskId) : [...ids, taskId]
    );
  }

  noteChipLabel(note: StickyNoteItem): string {
    const title = note.title.trim();
    if (title.length > 0) return title;
    const text = note.content.trim();
    return text.length > 24 ? `${text.slice(0, 24)}…` : text;
  }

  appendStickyNote(note: StickyNoteItem): void {
    const addition = note.content.trim();
    if (!addition) return;
    this.takeaway.update((current) => {
      const trimmed = current.trim();
      return trimmed.length > 0 ? `${trimmed}\n${addition}` : addition;
    });
  }

  onSubmit(): void {
    if (!this.canSubmit()) return;

    this.submitFinalize.emit({
      early_stop: this.earlyStop(),
      completed_task_ids: this.completedTaskIds(),
      takeaway: this.takeaway().trim() || null,
      self_confidence: this.selfConfidence(),
      actual_minutes: Math.max(1, this.elapsedMinutes()),
      checkin_time_sufficiency: this.checkinTimeSufficiency(),
      checkin_perceived_difficulty: this.checkinDifficulty(),
      checkin_focus_level: this.checkinFocusLevel(),
    });
  }
}
