import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AlertBannerComponent } from '../../ui/alert-banner/alert-banner.component';
import { DominoDeadlineOverrun, describeDeadlineOverrun } from './domino-outcome';

/**
 * Actionable notice shown after a Domino Shift pushes the schedule past target_date (UC-22).
 * It never changes the schedule itself: "Tối ưu lại lịch" only asks the host to create a DRAFT
 * proposal through the existing re-optimize flow, which the learner must still Apply.
 */
@Component({
  selector: 'ff-domino-outcome-notice',
  standalone: true,
  imports: [AlertBannerComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="space-y-2" data-testid="domino-overrun-notice" aria-label="Cảnh báo vượt hạn chót">
      <ff-alert-banner
        severity="warn"
        [title]="title()"
        [message]="message()"
        [dismissible]="true"
        (dismiss)="dismiss.emit()"
      />
      <div class="flex flex-wrap gap-2 pl-1">
        <button
          type="button"
          class="btn-pill-action primary h-9 px-4 text-[13px]"
          data-testid="domino-overrun-reoptimize-btn"
          (click)="reoptimize.emit(overrun().roadmapId)"
        >
          Tối ưu lại lịch (bản nháp)
        </button>
        <a
          routerLink="/availability"
          class="btn-pill-action outline inline-flex h-9 items-center px-4 text-[13px] no-underline"
          data-testid="domino-overrun-availability-link"
        >
          Tăng giờ rảnh
        </a>
      </div>
    </section>
  `,
})
export class DominoOutcomeNoticeComponent {
  readonly overrun = input.required<DominoDeadlineOverrun>();

  readonly reoptimize = output<string>();
  readonly dismiss = output<void>();

  readonly title = computed(() => {
    const name = this.overrun().roadmapTitle;
    return name ? `"${name}" sẽ trễ hạn sau khi dời lịch` : 'Lộ trình sẽ trễ hạn sau khi dời lịch';
  });

  readonly message = computed(() => describeDeadlineOverrun(this.overrun()));
}
