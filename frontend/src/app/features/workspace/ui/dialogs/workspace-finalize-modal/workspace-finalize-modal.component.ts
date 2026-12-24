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
import { AppConfirmService } from '@core/services/app-confirm.service';
import { evaluateTakeawayCheck } from '@core/services/workspace-session.service';
import { FfDialogComponent } from '@shared/ui/ff-dialog/ff-dialog.component';
import {
  FinalizeSessionRequest,
  StickyNoteItem,
  TaskResponse,
  TimeSufficiency,
} from '../../../models/workspace.model';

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
  templateUrl: './workspace-finalize-modal.component.html',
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
