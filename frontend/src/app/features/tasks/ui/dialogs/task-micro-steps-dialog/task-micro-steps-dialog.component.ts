import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import {
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  Sparkles,
  Trash2,
} from 'lucide-angular';
import {
  MICRO_STEP_MAX_COUNT,
  MICRO_STEP_MAX_MINUTES,
  MICRO_STEP_MIN_COUNT,
  MICRO_STEP_MIN_MINUTES,
  MicroStep,
  MicroStepSuggestion,
  TaskApiError,
  TaskResponse,
} from '../../../models/task.model';

/** Split a long or stalled task into 2–3 short steps (UC-EXEC-06). Nothing is saved until the learner confirms. */
@Component({
  selector: 'ff-task-micro-steps-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, FormsModule, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ Plus, Sparkles, Trash2 }),
    },
  ],
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="visibleChange.emit($event)"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [style]="{ width: 'min(94vw, 36rem)' }"
      header="Chia thành bước nhỏ"
      closeAriaLabel="Đóng"
      data-testid="micro-steps-dialog"
    >
      @if (task(); as current) {
        <form class="space-y-4 text-sm text-[var(--on-surface)]" (ngSubmit)="submit(current)">
          <p class="text-[var(--on-surface-variant)]">
            <strong class="text-[var(--on-surface)]">{{ current.title }}</strong>
            ({{ current.estimated_minutes }} phút). Chia thành {{ minCount }}–{{ maxCount }} bước,
            mỗi bước {{ minMinutes }}–{{ maxMinutes }} phút để dễ bắt đầu hơn.
          </p>

          <button
            type="button"
            class="btn-pill-action outline min-h-11"
            data-testid="micro-steps-suggest"
            [disabled]="suggesting() || submitting()"
            (click)="requestSuggestion.emit(current)"
          >
            <lucide-icon name="sparkles" [size]="16" aria-hidden="true" />
            {{ suggesting() ? 'AI đang gợi ý…' : suggestion() ? 'Gợi ý lại (1 lượt AI)' : 'Nhờ AI gợi ý (1 lượt AI)' }}
          </button>

          <p class="sr-only" role="status">{{ suggesting() ? 'AI đang gợi ý các bước' : '' }}</p>

          @if (apiError(); as err) {
            <p
              role="alert"
              data-testid="micro-steps-error"
              class="rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] p-3 text-[var(--error)]"
            >
              {{ err.message }}
            </p>
          }
          @if (suggestion()?.rationale; as rationale) {
            <p class="rounded-lg bg-[var(--surface-container-low)] p-3" data-testid="micro-steps-rationale">{{ rationale }}</p>
          }

          <ol class="space-y-3">
            @for (step of steps(); track $index; let i = $index) {
              <li class="space-y-2 rounded-lg border border-[var(--outline-variant)] p-3" data-testid="micro-step-item">
                <label class="block font-medium" [for]="'micro-step-title-' + i">Bước {{ i + 1 }}</label>
                <input
                  [id]="'micro-step-title-' + i"
                  [name]="'title-' + i"
                  type="text"
                  maxlength="255"
                  placeholder="Ví dụ: Đọc phần mở đầu và ghi 3 ý chính"
                  [ngModel]="step.title"
                  (ngModelChange)="patchStep(i, { title: $event })"
                  class="min-h-11 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3"
                />
                @if (step.description) {
                  <p class="text-xs text-[var(--on-surface-variant)]">{{ step.description }}</p>
                }
                <div class="flex flex-wrap items-center gap-2">
                  <label [for]="'micro-step-minutes-' + i">Số phút</label>
                  <input
                    [id]="'micro-step-minutes-' + i"
                    [name]="'minutes-' + i"
                    type="number"
                    inputmode="numeric"
                    [min]="minMinutes"
                    [max]="maxMinutes"
                    step="5"
                    [ngModel]="step.estimated_minutes"
                    (ngModelChange)="patchStep(i, { estimated_minutes: $event })"
                    class="ff-tabular min-h-11 w-24 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3"
                  />
                  @if (steps().length > minCount) {
                    <button
                      type="button"
                      class="btn-pill-action ghost ml-auto min-h-11"
                      [attr.aria-label]="'Bỏ bước ' + (i + 1)"
                      (click)="removeStep(i)"
                    >
                      <lucide-icon name="trash-2" [size]="16" aria-hidden="true" /> Bỏ
                    </button>
                  }
                </div>
              </li>
            }
          </ol>

          @if (steps().length < maxCount) {
            <button type="button" class="btn-pill-action ghost min-h-11" data-testid="micro-steps-add" (click)="addStep()">
              <lucide-icon name="plus" [size]="16" aria-hidden="true" /> Thêm bước
            </button>
          }

          <p
            data-testid="micro-steps-summary"
            [class]="remaining() < 0 ? 'text-[var(--error)]' : 'text-[var(--on-surface-variant)]'"
          >
            @if (remaining() < 0) {
              Các bước đang dài hơn nhiệm vụ {{ -remaining() }} phút. Hãy giảm bớt.
            } @else if (remaining() >= minMinutes) {
              Còn {{ remaining() }} phút giữ lại ở nhiệm vụ gốc để học sau.
            } @else {
              Các bước này thay thế cho nhiệm vụ gốc.
            }
          </p>

          <div class="flex flex-wrap justify-end gap-2">
            <button type="button" class="btn-pill-action outline min-h-11" (click)="visibleChange.emit(false)">Để sau</button>
            <button
              type="submit"
              class="btn-pill-action primary min-h-11"
              data-testid="micro-steps-submit"
              [disabled]="!canSubmit()"
            >
              {{ submitting() ? 'Đang lưu…' : 'Chia nhiệm vụ' }}
            </button>
          </div>
        </form>
      }
    </p-dialog>
  `,
})
export class TaskMicroStepsDialogComponent {
  readonly visible = input(false);
  readonly task = input<TaskResponse | null>(null);
  readonly suggestion = input<MicroStepSuggestion | null>(null);
  readonly suggesting = input(false);
  readonly submitting = input(false);
  readonly apiError = input<TaskApiError | null>(null);

  readonly visibleChange = output<boolean>();
  readonly requestSuggestion = output<TaskResponse>();
  readonly submitSteps = output<{ taskId: string; steps: MicroStep[] }>();

  protected readonly minCount = MICRO_STEP_MIN_COUNT;
  protected readonly maxCount = MICRO_STEP_MAX_COUNT;
  protected readonly minMinutes = MICRO_STEP_MIN_MINUTES;
  protected readonly maxMinutes = MICRO_STEP_MAX_MINUTES;

  /** Starts from the AI suggestion, or two blank steps; the learner can edit either. */
  protected readonly steps = linkedSignal<
    { taskId: string | undefined; suggestion: MicroStepSuggestion | null },
    MicroStep[]
  >({
    source: () => ({ taskId: this.task()?.id, suggestion: this.suggestion() }),
    computation: ({ suggestion }) =>
      suggestion?.steps.map(step => ({ ...step })) ?? [this.blankStep(), this.blankStep()],
  });

  protected readonly remaining = computed(
    () =>
      (this.task()?.estimated_minutes ?? 0) -
      this.steps().reduce((total, step) => total + (step.estimated_minutes || 0), 0)
  );

  protected readonly canSubmit = computed(
    () =>
      !this.submitting() &&
      !this.suggesting() &&
      this.remaining() >= 0 &&
      this.steps().every(
        step =>
          step.title.trim().length > 0 &&
          Number.isInteger(step.estimated_minutes) &&
          step.estimated_minutes >= MICRO_STEP_MIN_MINUTES &&
          step.estimated_minutes <= MICRO_STEP_MAX_MINUTES
      )
  );

  protected patchStep(index: number, change: Partial<MicroStep>): void {
    this.steps.update(list => list.map((step, i) => (i === index ? { ...step, ...change } : step)));
  }

  protected addStep(): void {
    this.steps.update(list => [...list, this.blankStep()]);
  }

  protected removeStep(index: number): void {
    this.steps.update(list => list.filter((_, i) => i !== index));
  }

  protected submit(task: TaskResponse): void {
    if (!this.canSubmit()) return;
    this.submitSteps.emit({
      taskId: task.id,
      steps: this.steps().map(step => ({ ...step, title: step.title.trim() })),
    });
  }

  private blankStep(): MicroStep {
    return { title: '', description: null, estimated_minutes: MICRO_STEP_MIN_MINUTES };
  }
}
