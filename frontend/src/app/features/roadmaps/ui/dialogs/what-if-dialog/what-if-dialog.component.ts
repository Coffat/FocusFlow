import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  linkedSignal,
  model,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import { finalize } from 'rxjs';
import { normalizeApiError } from '@core/api/error-messages';
import { AuthService } from '@core/services/auth.service';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '@shared/utils/date-time';
import { RoadmapService } from '../../../data/roadmap.service';

const MIN_DAILY_MINUTES = 30;
const MAX_DAILY_MINUTES = 480;

/** Try another daily pace or deadline (UC-PLAN-06). Produces a draft only. */
@Component({
  selector: 'ff-what-if-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, FormsModule],
  template: `
    <p-dialog
      [(visible)]="visible"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [style]="{ width: 'min(94vw, 32rem)' }"
      header="Thử nhịp học khác"
      closeAriaLabel="Đóng"
      data-testid="what-if-dialog"
    >
      <form class="space-y-4 text-sm text-[var(--on-surface)]" (ngSubmit)="submit()">
        <p class="text-[var(--on-surface-variant)]">
          Xem ngày học xong thay đổi thế nào nếu bạn đổi nhịp học. Lịch hiện tại được giữ nguyên và không tốn lượt AI.
        </p>

        <div class="space-y-1">
          <label for="what-if-minutes" class="block font-medium">Số phút học mỗi ngày</label>
          <input
            id="what-if-minutes"
            name="minutes"
            type="number"
            inputmode="numeric"
            step="15"
            [min]="minMinutes"
            [max]="maxMinutes"
            placeholder="Giữ như hiện tại"
            data-testid="what-if-minutes"
            aria-describedby="what-if-minutes-help"
            [attr.aria-invalid]="minutesInvalid()"
            [ngModel]="minutes()"
            (ngModelChange)="minutes.set($event)"
            class="min-h-11 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3"
          />
          <p
            id="what-if-minutes-help"
            class="text-xs"
            [class]="minutesInvalid() ? 'text-[var(--error)]' : 'text-[var(--on-surface-variant)]'"
          >
            Từ {{ minMinutes }} đến {{ maxMinutes }} phút, chỉ tính những ngày bạn có giờ rảnh.
          </p>
        </div>

        <div class="space-y-1">
          <label for="what-if-date" class="block font-medium">Ngày mục tiêu</label>
          <input
            id="what-if-date"
            name="date"
            type="date"
            [min]="tomorrow()"
            data-testid="what-if-date"
            aria-describedby="what-if-date-help"
            [attr.aria-invalid]="dateInvalid()"
            [ngModel]="targetDate()"
            (ngModelChange)="targetDate.set($event)"
            class="min-h-11 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3"
          />
          <p
            id="what-if-date-help"
            class="text-xs"
            [class]="dateInvalid() ? 'text-[var(--error)]' : 'text-[var(--on-surface-variant)]'"
          >
            {{ dateInvalid() ? 'Hãy chọn một ngày sau hôm nay.' : 'Bỏ trống nếu muốn giữ ngày mục tiêu hiện tại.' }}
          </p>
        </div>

        @if (draftExists()) {
          <p
            role="alert"
            data-testid="what-if-draft-warning"
            class="rounded-lg border border-[var(--warning)]/50 bg-[var(--warning-soft)] p-3"
          >
            Bạn đang có một bản nháp lịch học chưa áp dụng. Thử kịch bản này sẽ thay thế bản nháp đó.
          </p>
        } @else if (error()) {
          <p
            role="alert"
            data-testid="what-if-error"
            class="rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] p-3 text-[var(--error)]"
          >
            {{ error() }}
          </p>
        }

        <div class="flex flex-wrap justify-end gap-2">
          <button type="button" class="btn-pill-action outline min-h-11" (click)="visible.set(false)">Đóng</button>
          <button
            type="submit"
            class="btn-pill-action primary min-h-11"
            data-testid="what-if-submit"
            [disabled]="!canSubmit()"
          >
            {{ submitting() ? 'Đang tính…' : draftExists() ? 'Thay bản nháp và thử' : 'Xem kết quả' }}
          </button>
        </div>
      </form>
    </p-dialog>
  `,
})
export class WhatIfDialogComponent {
  private readonly roadmapService = inject(RoadmapService);
  private readonly authService = inject(AuthService);
  private readonly destroyRef = inject(DestroyRef);

  readonly visible = model(false);
  readonly roadmapId = input.required<string>();
  /** A new draft is ready to review. */
  readonly simulated = output<void>();

  protected readonly minMinutes = MIN_DAILY_MINUTES;
  protected readonly maxMinutes = MAX_DAILY_MINUTES;

  // Each opening starts from an empty form.
  protected readonly minutes = linkedSignal<boolean, number | null>({
    source: this.visible,
    computation: () => null,
  });
  protected readonly targetDate = linkedSignal<boolean, string>({
    source: this.visible,
    computation: () => '',
  });
  protected readonly draftExists = linkedSignal<boolean, boolean>({
    source: this.visible,
    computation: () => false,
  });
  protected readonly error = linkedSignal<boolean, string | null>({
    source: this.visible,
    computation: () => null,
  });
  protected readonly submitting = signal(false);

  protected readonly tomorrow = computed(() => {
    this.visible();
    return addDaysToIsoDateUtc(
      formatIsoDateInTimeZone(new Date(), this.authService.userTimezone()),
      1
    );
  });
  protected readonly minutesInvalid = computed(() => {
    const value = this.minutes();
    return (
      value !== null &&
      (!Number.isInteger(value) || value < MIN_DAILY_MINUTES || value > MAX_DAILY_MINUTES)
    );
  });
  protected readonly dateInvalid = computed(
    () => !!this.targetDate() && this.targetDate() < this.tomorrow()
  );
  protected readonly canSubmit = computed(
    () =>
      !this.submitting() &&
      (this.minutes() !== null || !!this.targetDate()) &&
      !this.minutesInvalid() &&
      !this.dateInvalid()
  );

  protected submit(): void {
    if (!this.canSubmit()) return;
    this.submitting.set(true);
    this.error.set(null);
    this.roadmapService
      .simulateWhatIf(this.roadmapId(), {
        daily_minutes: this.minutes(),
        target_date: this.targetDate() || null,
        replace_existing_draft: this.draftExists(),
      })
      .pipe(
        finalize(() => this.submitting.set(false)),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe({
        next: () => {
          this.visible.set(false);
          this.simulated.emit();
        },
        error: (err: unknown) => {
          const parsed = normalizeApiError(err, 'Chưa thể tính thử kịch bản này.');
          if (parsed.code === 'UNAPPLIED_DRAFT_EXISTS') {
            this.draftExists.set(true);
          } else {
            this.error.set(parsed.message);
          }
        },
      });
  }
}
