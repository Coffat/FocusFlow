import { AppIconComponent } from '../../../../shared/ui/app-icon/app-icon.component';
import {
  Component,
  ChangeDetectionStrategy,
  signal,
  output,
  input,
  ElementRef,
  viewChildren,
  OnDestroy,
  OnInit
} from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-otp-input',
  standalone: true,
  imports: [AppIconComponent, CommonModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="space-y-5">
      <div class="flex items-center justify-between mb-2.5">
        <label class="font-sans text-[13px] uppercase tracking-wider text-secondary font-medium">
          {{ label() }}
        </label>
        @if (isAutoFilled()) {
          <span class="text-[13px] text-primary font-medium">Đã nhận diện mã</span>
        }
      </div>

      <!-- 6-digit grid container -->
      <div class="grid grid-cols-6 gap-2.5 sm:gap-3.5">
        @for (item of digits(); track $index) {
          <input
            #inputBox
            type="text"
            inputmode="numeric"
            pattern="[0-9]*"
            maxlength="1"
            [value]="item"
            [disabled]="disabled()"
            (input)="onInput($event, $index)"
            (keydown)="onKeyDown($event, $index)"
            (paste)="onPaste($event)"
            [placeholder]="placeholder()"
            class="w-full h-14 sm:h-16 text-center font-mono text-2xl sm:text-3xl font-medium bg-surface-container-lowest border border-outline-variant/80 rounded-xl text-on-surface focus:border-on-surface focus:ring-1 focus:ring-on-surface focus:bg-white transition-all outline-none disabled:opacity-50 disabled:cursor-not-allowed shadow-2xs"
            [class.border-on-surface]="item !== ''"
            [attr.aria-label]="'Chữ số OTP ' + ($index + 1)"
          />
        }
      </div>

      <!-- Countdown & Resend action bar -->
      <div class="flex items-center justify-between py-1.5 font-sans text-[13px] sm:text-sm">
        <span class="text-secondary flex items-center gap-1.5">
          <ff-icon name="schedule" [size]="15" class="text-secondary" />
          Chưa nhận được mã?
        </span>
        <div>
          @if (timerSeconds() > 0) {
            <span data-testid="otp-resend-timer" class="tabular-nums text-secondary font-medium">
              Gửi lại sau {{ formattedTimer() }}
            </span>
          } @else {
            <button
              type="button"
              (click)="onResend()"
              [disabled]="disabled()"
              class="text-primary hover:underline font-semibold cursor-pointer disabled:opacity-50"
            >
              Gửi lại mã ngay
            </button>
          }
        </div>
      </div>
    </div>
  `
})
export class OtpInputComponent implements OnInit, OnDestroy {
  readonly label = input<string>('MÃ XÁC THỰC BẢO MẬT');
  readonly placeholder = input<string>('·');
  readonly disabled = input<boolean>(false);
  readonly initialSeconds = input<number>(60);

  readonly codeChange = output<string>();
  readonly codeCompleted = output<string>();
  readonly resend = output<void>();

  readonly inputBoxes = viewChildren<ElementRef<HTMLInputElement>>('inputBox');

  readonly digits = signal<string[]>(['', '', '', '', '', '']);
  readonly timerSeconds = signal<number>(60);
  readonly isAutoFilled = signal<boolean>(false);

  private timerInterval?: ReturnType<typeof setInterval>;
  private targetTimestamp?: number;

  ngOnInit() {
    this.timerSeconds.set(this.initialSeconds());
    this.startTimer();
  }

  ngOnDestroy() {
    this.stopTimer();
  }

  startTimer() {
    this.stopTimer();
    this.targetTimestamp = Date.now() + this.initialSeconds() * 1000;
    this.updateRemainingTime();
    this.timerInterval = setInterval(() => {
      this.updateRemainingTime();
    }, 500);
  }

  stopTimer() {
    if (this.timerInterval) {
      clearInterval(this.timerInterval);
      this.timerInterval = undefined;
    }
  }

  private updateRemainingTime() {
    if (!this.targetTimestamp) return;
    const remainingMs = this.targetTimestamp - Date.now();
    const remainingSec = Math.max(0, Math.ceil(remainingMs / 1000));
    this.timerSeconds.set(remainingSec);
    if (remainingSec <= 0) {
      this.stopTimer();
    }
  }

  formattedTimer(): string {
    const sec = this.timerSeconds();
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  }

  onInput(event: Event, index: number) {
    const input = event.target as HTMLInputElement;
    const value = input.value.replace(/[^0-9]/g, '');

    const currentDigits = [...this.digits()];
    currentDigits[index] = value ? value[value.length - 1] : '';
    this.digits.set(currentDigits);
    input.value = currentDigits[index];

    const currentCode = currentDigits.join('');
    this.codeChange.emit(currentCode);

    if (value && index < 5) {
      const boxes = this.inputBoxes();
      if (boxes && boxes[index + 1]) {
        boxes[index + 1].nativeElement.focus();
        boxes[index + 1].nativeElement.select();
      }
    }

    if (currentCode.length === 6) {
      this.codeCompleted.emit(currentCode);
    }
  }

  onKeyDown(event: KeyboardEvent, index: number) {
    if (event.key === 'Backspace') {
      const currentDigits = [...this.digits()];
      if (!currentDigits[index] && index > 0) {
        const boxes = this.inputBoxes();
        if (boxes && boxes[index - 1]) {
          boxes[index - 1].nativeElement.focus();
          boxes[index - 1].nativeElement.select();
        }
      }
    } else if (event.key === 'ArrowLeft' && index > 0) {
      const boxes = this.inputBoxes();
      boxes[index - 1]?.nativeElement.focus();
    } else if (event.key === 'ArrowRight' && index < 5) {
      const boxes = this.inputBoxes();
      boxes[index + 1]?.nativeElement.focus();
    }
  }

  onPaste(event: ClipboardEvent) {
    event.preventDefault();
    const pasted = event.clipboardData?.getData('text') || '';
    const cleanNumbers = pasted.replace(/[^0-9]/g, '').slice(0, 6);
    if (!cleanNumbers) return;

    const currentDigits = [...this.digits()];
    for (let i = 0; i < 6; i++) {
      currentDigits[i] = cleanNumbers[i] || '';
    }
    this.digits.set(currentDigits);
    this.isAutoFilled.set(true);

    const fullCode = currentDigits.join('');
    this.codeChange.emit(fullCode);

    const boxes = this.inputBoxes();
    const nextEmptyIndex = currentDigits.findIndex((d) => !d);
    const targetIndex = nextEmptyIndex === -1 ? 5 : nextEmptyIndex;
    if (boxes && boxes[targetIndex]) {
      boxes[targetIndex].nativeElement.focus();
    }

    if (fullCode.length === 6) {
      this.codeCompleted.emit(fullCode);
    }
  }

  onResend() {
    this.startTimer();
    this.resend.emit();
  }

  clear() {
    this.digits.set(['', '', '', '', '', '']);
    this.isAutoFilled.set(false);
    this.codeChange.emit('');
    const boxes = this.inputBoxes();
    boxes[0]?.nativeElement.focus();
  }
}
