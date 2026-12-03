import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  CheckCircle2,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import { evaluateTakeawayCheck } from '../../../core/services/workspace-session.service';
import {
  CompleteTaskRequest,
  TaskApiError,
  TaskResponse,
} from '../models/task.model';

const CONFIDENCE_LABELS: Record<number, string> = {
  1: 'Rất mơ hồ',
  2: 'Cần ôn thêm',
  3: 'Nắm cơ bản',
  4: 'Khá vững',
  5: 'Thành thạo',
};

@Component({
  selector: 'ff-task-complete-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, Dialog, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ AlertTriangle, CheckCircle2 }),
    },
  ],
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="onDialogVisibleChange($event)"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [dismissableMask]="true"
      [style]="{ width: 'min(94vw, 31rem)' }"
      header="Hoàn thành nhiệm vụ & Ghi nhận Key Takeaway"
      data-testid="complete-task-dialog"
    >
      @if (task(); as current) {
        <div class="space-y-4 pt-1">
          <div class="p-3 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)]">
            <p class="ff-eyebrow">Nhiệm vụ đang hoàn tất</p>
            <p class="text-sm font-medium text-[var(--on-surface)] mt-0.5">{{ current.title }}</p>
          </div>

          @if (apiError(); as err) {
            <div
              role="alert"
              class="p-3 rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] text-xs text-[var(--error)] space-y-0.5"
            >
              <div class="font-semibold flex items-center gap-1.5">
                <lucide-icon name="alert-triangle" [size]="13" aria-hidden="true"></lucide-icon>
                <span>{{ err.message }}</span>
              </div>
              @if (err.code) {
                <div class="ff-tabular text-[11px] opacity-80">Mã lỗi: {{ err.code }}</div>
              }
            </div>
          }

          <!-- Required Key Takeaway -->
          <div class="space-y-1.5">
            <label
              for="complete-takeaway-input"
              class="block text-xs font-semibold text-[var(--on-surface)]"
            >
              Key Takeaway (bắt buộc &ge; 30 ký tự &amp; &ge; 6 từ khác nhau) *
            </label>
            <textarea
              id="complete-takeaway-input"
              rows="4"
              data-testid="complete-takeaway-input"
              [ngModel]="takeaway()"
              (ngModelChange)="takeaway.set($event)"
              placeholder="Tóm tắt kiến thức cốt lõi bạn đã rút ra hoặc điểm cần nhớ để củng cố trí nhớ dài hạn..."
              class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-3 text-sm text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)]/70 focus:outline-none focus:border-[var(--primary)]"
            ></textarea>

            <div class="flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <div class="flex items-center gap-3 ff-tabular">
                <span [class]="takeawayCheck().hasMinChars ? 'text-[var(--primary)] font-semibold' : 'text-[var(--on-surface-variant)]'">
                  {{ takeawayCheck().charCount }}/30 ký tự
                </span>
                <span [class]="takeawayCheck().hasMinWords ? 'text-[var(--primary)] font-semibold' : 'text-[var(--on-surface-variant)]'">
                  {{ takeawayCheck().distinctWordCount }}/6 từ
                </span>
              </div>
              @if (takeawayCheck().isValid) {
                <span class="inline-flex items-center gap-1 text-[var(--primary)] font-medium">
                  <lucide-icon name="check-circle-2" [size]="12" aria-hidden="true"></lucide-icon>
                  <span>Đạt chuẩn ghi nhớ</span>
                </span>
              } @else if (takeawayCheck().charCount >= 30 && !takeawayCheck().hasAlpha) {
                <span class="text-[var(--error)]" data-testid="complete-takeaway-alpha-error">
                  Cần chứa từ ngữ có nghĩa.
                </span>
              } @else if (takeaway().trim().length > 0 && !takeawayCheck().hasNoRepeatedChars) {
                <span class="text-[var(--error)]">Không lặp ký tự vô nghĩa</span>
              }
            </div>
          </div>

          <!-- Self Confidence 1..5 -->
          <div class="space-y-2">
            <div class="flex items-center justify-between text-xs">
              <span class="font-semibold text-[var(--on-surface)]">Mức độ tự tin nắm vững (1–5) *</span>
              <span class="text-[var(--primary)] font-medium">
                {{ confidenceLabel() }}
              </span>
            </div>

            <div class="grid grid-cols-5 gap-2" role="radiogroup" aria-label="Mức độ tự tin từ 1 đến 5">
              @for (score of scores; track score) {
                <button
                  type="button"
                  role="radio"
                  [attr.aria-checked]="confidence() === score"
                  [attr.data-testid]="'confidence-btn-' + score"
                  (click)="confidence.set(score)"
                  class="ff-tabular h-9 rounded-lg text-xs font-semibold border transition-colors cursor-pointer"
                  [class]="
                    confidence() === score
                      ? 'bg-[var(--primary)] text-[var(--on-primary)] border-[var(--primary)]'
                      : 'bg-[var(--surface-container-lowest)] text-[var(--on-surface)] border-[var(--outline-variant)] hover:bg-[var(--surface-container-low)]'
                  "
                >
                  {{ score }}
                </button>
              }
            </div>
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-[var(--outline-variant)]">
            <button
              type="button"
              (click)="onDialogVisibleChange(false)"
              class="btn-pill-action outline"
            >
              Hủy
            </button>
            <button
              type="button"
              data-testid="submit-complete-task-btn"
              [disabled]="submitting() || !canSubmit()"
              (click)="onSubmit(current)"
              class="btn-pill-action primary"
            >
              {{ submitting() ? 'Đang lưu...' : 'Xác nhận hoàn thành' }}
            </button>
          </div>
        </div>
      }
    </p-dialog>
  `,
})
export class TaskCompleteDialogComponent {
  private readonly appConfirm = inject(AppConfirmService);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly dialogRef = viewChild(Dialog);

  readonly visible = input<boolean>(false);
  readonly task = input<TaskResponse | null>(null);
  readonly submitting = input<boolean>(false);
  readonly apiError = input<TaskApiError | null>(null);

  readonly visibleChange = output<boolean>();
  readonly submitComplete = output<{ taskId: string; payload: CompleteTaskRequest }>();

  protected readonly scores = [1, 2, 3, 4, 5] as const;
  protected readonly takeaway = signal<string>('');
  protected readonly confidence = signal<number>(4);

  protected readonly takeawayCheck = computed(() => evaluateTakeawayCheck(this.takeaway()));

  protected readonly confidenceLabel = computed(
    () => CONFIDENCE_LABELS[this.confidence()] ?? ''
  );

  protected readonly canSubmit = computed(
    () =>
      this.takeawayCheck().isValid &&
      this.confidence() >= 1 &&
      this.confidence() <= 5
  );

  constructor() {
    effect(() => {
      const open = this.visible();
      const target = this.task();
      if (open && target) {
        untracked(() => {
          this.takeaway.set('');
          this.confidence.set(4);
        });
      }
    });
  }

  protected async onDialogVisibleChange(next: boolean): Promise<void> {
    if (next) {
      this.visibleChange.emit(true);
      return;
    }
    if (this.takeaway().trim().length > 0) {
      const confirmed = await this.appConfirm.confirmDiscardUnsaved();
      if (!confirmed) {
        const dlg = this.dialogRef();
        if (dlg) {
          dlg.visible = true;
        }
        this.cdr.markForCheck();
        return;
      }
    }
    this.visibleChange.emit(false);
  }

  protected onSubmit(task: TaskResponse): void {
    if (!this.canSubmit()) {
      return;
    }
    this.submitComplete.emit({
      taskId: task.id,
      payload: {
        takeaway: this.takeaway().trim(),
        self_confidence: this.confidence(),
      },
    });
  }
}
