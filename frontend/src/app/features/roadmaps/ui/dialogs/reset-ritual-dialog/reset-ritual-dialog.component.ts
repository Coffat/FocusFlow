import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  linkedSignal,
  model,
  output,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import { AuthService } from '@core/services/auth.service';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '@shared/utils/date-time';
import { ResetRitualRequest } from '../../../models/roadmap.model';

interface Choice<T extends string> {
  readonly value: T;
  readonly label: string;
  readonly hint: string;
}

const REASONS: readonly Choice<ResetRitualRequest['disruption_category']>[] = [
  { value: 'LEGITIMATE_HEALTH', label: 'Sức khỏe', hint: 'Bạn cần thời gian để nghỉ ngơi, hồi phục.' },
  { value: 'LEGITIMATE_WORK_SCHOOL', label: 'Bận việc hoặc việc trường', hint: 'Công việc, thi cử chiếm hết thời gian.' },
  { value: 'PLAN_OVERLOAD', label: 'Kế hoạch quá nặng', hint: 'Lịch cũ dày hơn sức học thực tế.' },
  { value: 'AVOIDANCE', label: 'Khó bắt đầu lại', hint: 'Bạn thấy ngại hoặc chưa biết bắt đầu từ đâu.' },
];

const DIRECTIONS: readonly Choice<ResetRitualRequest['strategy']>[] = [
  { value: 'LIGHT_REBOOT', label: 'Bắt đầu bằng một tuần nhẹ', hint: 'Giữ đủ nội dung, tuần đầu mỗi ngày chỉ học một phiên ngắn.' },
  { value: 'RESCOPE', label: 'Bớt phạm vi', hint: 'Tập trung vào phần quan trọng, phần còn lại chuyển vào Hàng chờ.' },
];

/** Reset Ritual (UC-24): reason, direction, then an AI draft to review. */
@Component({
  selector: 'ff-reset-ritual-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, FormsModule],
  template: `
    <p-dialog
      [(visible)]="visible"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [style]="{ width: 'min(94vw, 36rem)' }"
      header="Bắt đầu lại nhẹ nhàng"
      closeAriaLabel="Đóng"
      data-testid="reset-ritual-dialog"
    >
      <form class="space-y-5 text-sm text-[var(--on-surface)]" (ngSubmit)="submit()">
        <p class="text-[var(--on-surface-variant)]">
          Bạn đã nghỉ {{ idleDays() }} ngày. Phần đã học vẫn được giữ nguyên, giờ chỉ cần chọn cách quay lại.
        </p>

        <fieldset class="space-y-2">
          <legend class="mb-2 font-medium">Điều gì đã làm gián đoạn?</legend>
          @for (item of reasons; track item.value) {
            <label class="choice">
              <input
                type="radio"
                name="reason"
                [value]="item.value"
                [attr.data-testid]="'reset-reason-' + item.value"
                [ngModel]="reason()"
                (ngModelChange)="reason.set($event)"
              />
              <span><strong>{{ item.label }}</strong><small>{{ item.hint }}</small></span>
            </label>
          }
        </fieldset>

        <fieldset class="space-y-2">
          <legend class="mb-2 font-medium">Bạn muốn quay lại thế nào?</legend>
          @for (item of directions; track item.value) {
            <label class="choice">
              <input
                type="radio"
                name="direction"
                [value]="item.value"
                [attr.data-testid]="'reset-strategy-' + item.value"
                [ngModel]="direction()"
                (ngModelChange)="direction.set($event)"
              />
              <span><strong>{{ item.label }}</strong><small>{{ item.hint }}</small></span>
            </label>
          }
        </fieldset>

        <div class="space-y-1">
          <label for="reset-date" class="block font-medium">Ngày mục tiêu mới (tùy chọn)</label>
          <input
            id="reset-date"
            name="date"
            type="date"
            [min]="tomorrow()"
            data-testid="reset-date"
            aria-describedby="reset-date-help"
            [attr.aria-invalid]="dateInvalid()"
            [ngModel]="targetDate()"
            (ngModelChange)="targetDate.set($event)"
            class="min-h-11 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3"
          />
          <p
            id="reset-date-help"
            class="text-xs"
            [class]="dateInvalid() ? 'text-[var(--error)]' : 'text-[var(--on-surface-variant)]'"
          >
            {{ dateInvalid() ? 'Hãy chọn một ngày sau hôm nay.' : 'Bỏ trống nếu muốn giữ ngày mục tiêu hiện tại.' }}
          </p>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            class="btn-pill-action ghost min-h-11"
            data-testid="reset-archive"
            (click)="requestArchive()"
          >
            Lưu trữ lộ trình này
          </button>
          <button
            type="submit"
            class="btn-pill-action primary min-h-11"
            data-testid="reset-submit"
            [disabled]="!canSubmit()"
          >
            Tạo kế hoạch học lại (1 lượt AI)
          </button>
        </div>
      </form>
    </p-dialog>
  `,
  styles: [`
    .choice {
      display: flex;
      align-items: flex-start;
      gap: 0.75rem;
      min-height: 44px;
      padding: 0.625rem 0.75rem;
      border: 1px solid var(--outline-variant);
      border-radius: 0.5rem;
      cursor: pointer;
    }
    .choice:has(input:checked) { border-color: var(--primary); background: var(--primary-soft); }
    .choice:focus-within { outline: 2px solid var(--primary); outline-offset: 2px; }
    .choice input { margin-top: 0.2rem; accent-color: var(--primary); }
    .choice strong { display: block; font-weight: 500; }
    .choice small { color: var(--on-surface-variant); }
  `],
})
export class ResetRitualDialogComponent {
  private readonly authService = inject(AuthService);

  readonly visible = model(false);
  readonly idleDays = input(0);
  readonly startReset = output<ResetRitualRequest>();
  readonly archive = output<void>();

  protected readonly reasons = REASONS;
  protected readonly directions = DIRECTIONS;

  protected readonly reason = linkedSignal<boolean, ResetRitualRequest['disruption_category'] | null>({
    source: this.visible,
    computation: () => null,
  });
  protected readonly direction = linkedSignal<boolean, ResetRitualRequest['strategy']>({
    source: this.visible,
    computation: () => 'LIGHT_REBOOT',
  });
  protected readonly targetDate = linkedSignal<boolean, string>({
    source: this.visible,
    computation: () => '',
  });

  protected readonly tomorrow = computed(() => {
    this.visible();
    return addDaysToIsoDateUtc(
      formatIsoDateInTimeZone(new Date(), this.authService.userTimezone()),
      1
    );
  });
  protected readonly dateInvalid = computed(
    () => !!this.targetDate() && this.targetDate() < this.tomorrow()
  );
  protected readonly canSubmit = computed(() => this.reason() !== null && !this.dateInvalid());

  protected submit(): void {
    const reason = this.reason();
    if (!reason || !this.canSubmit()) return;
    const payload: ResetRitualRequest = {
      strategy: this.direction(),
      disruption_category: reason,
      target_date: this.targetDate() || null,
    };
    this.visible.set(false);
    this.startReset.emit(payload);
  }

  protected requestArchive(): void {
    this.visible.set(false);
    this.archive.emit();
  }
}
