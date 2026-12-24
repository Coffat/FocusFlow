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
import { AppConfirmService } from '@core/services/app-confirm.service';
import { evaluateTakeawayCheck } from '@core/services/workspace-session.service';
import {
  CompleteTaskRequest,
  TaskApiError,
  TaskResponse,
} from '../../../models/task.model';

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
  templateUrl: './task-complete-dialog.component.html',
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
