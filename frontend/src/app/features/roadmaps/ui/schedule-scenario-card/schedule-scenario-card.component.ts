import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { formatSessionTime } from '@shared/utils/date-time';
import type { ResetSummary, WhatIfSummary } from '../../data/roadmap.service';

/** What a What-if or Reset Ritual draft would change, shown before Apply. */
@Component({
  selector: 'ff-schedule-scenario-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DatePipe, RouterLink],
  template: `
    @if (whatIf(); as w) {
      <section class="scenario" data-testid="what-if-result" aria-label="Kết quả kịch bản">
        <dl>
          @if (w.dailyMinutes !== null) {
            <div><dt>Nhịp học thử</dt><dd>{{ w.dailyMinutes }} phút mỗi ngày</dd></div>
          }
          @if (w.targetDate) {
            <div><dt>Ngày mục tiêu thử</dt><dd>{{ w.targetDate | date: 'dd/MM/yyyy' }}</dd></div>
          }
          <div>
            <dt>Ngày học xong</dt>
            <dd data-testid="what-if-end-date">
              @if (w.unscheduledCount > 0 || !w.projectedEndDate) {
                Chưa xác định, còn {{ w.unscheduledCount }} bài chưa xếp được
              } @else {
                {{ w.projectedEndDate | date: 'dd/MM/yyyy' }}
                <small>{{ shiftLabel(w) }}</small>
              }
            </dd>
          </div>
          @if (w.unscheduledCount === 0 && w.daysBeforeTarget !== null) {
            <div>
              <dt>So với ngày mục tiêu</dt>
              <dd>
                {{ w.daysBeforeTarget > 0 ? 'Sớm ' + w.daysBeforeTarget + ' ngày' : w.daysBeforeTarget < 0 ? 'Trễ ' + -w.daysBeforeTarget + ' ngày' : 'Đúng ngày' }}
              </dd>
            </div>
          }
          <div><dt>Số ngày có buổi học</dt><dd>{{ w.studyDaysCount }} ngày</dd></div>
        </dl>
        @if (!w.fitsCurrentAvailability) {
          <p class="note" role="note" data-testid="what-if-availability-note">
            Kịch bản này cần nhiều giờ hơn giờ rảnh bạn đã khai báo, nên chưa áp dụng được ngay.
            <a routerLink="/availability">Cập nhật giờ rảnh</a> rồi thử lại.
          </p>
        }
      </section>
    }
    @if (reset(); as r) {
      <section class="scenario" data-testid="reset-result" aria-label="Kế hoạch học lại">
        <h4>{{ r.title }}</h4>
        <p>{{ r.rationale }}</p>
        <dl>
          <div>
            <dt>{{ r.lightDays }} ngày đầu</dt>
            <dd>Tối đa {{ r.lightDailyMinutes }} phút mỗi ngày</dd>
          </div>
          <div><dt>Tuần đầu tiên</dt><dd>{{ r.firstWeekMinutes }} phút</dd></div>
          @if (r.nextSessionStart) {
            <div><dt>Buổi học đầu tiên</dt><dd>{{ sessionTime(r.nextSessionStart) }}</dd></div>
          }
          <div>
            <dt>Ngày học xong</dt>
            <dd>
              @if (r.unscheduledCount > 0 || !r.projectedEndDate) {
                Chưa xác định, còn {{ r.unscheduledCount }} bài chưa xếp được
              } @else {
                {{ r.projectedEndDate | date: 'dd/MM/yyyy' }}
              }
            </dd>
          </div>
          @if (r.targetDate) {
            <div><dt>Ngày mục tiêu</dt><dd>{{ r.targetDate | date: 'dd/MM/yyyy' }}</dd></div>
          }
        </dl>
        @if (r.deferredMilestones.length) {
          <p><strong>Tạm chuyển vào Hàng chờ:</strong> {{ r.deferredMilestones.join(', ') }}. Bạn có thể xếp lại lịch cho các bài này bất cứ lúc nào.</p>
        }
      </section>
    }
  `,
  styles: [`
    .scenario { padding-block: 0.875rem; font-size: 0.875rem; }
    h4 { margin: 0 0 0.375rem; font-weight: 600; }
    p { margin: 0; line-height: 1.6; color: var(--on-surface-variant); }
    dl { display: grid; gap: 0.75rem; margin: 0.75rem 0; grid-template-columns: repeat(auto-fit, minmax(min(13rem, 100%), 1fr)); }
    dt { color: var(--on-surface-variant); }
    dd { margin: 0; font-weight: 500; }
    small { display: block; font-weight: 400; color: var(--on-surface-variant); }
    .note { padding: 0.75rem; border: 1px solid var(--warning); border-radius: 0.5rem; background: var(--warning-soft); color: var(--on-surface); }
    a { color: var(--primary); text-decoration: underline; }
  `],
})
export class ScheduleScenarioCardComponent {
  readonly whatIf = input<WhatIfSummary | null>(null);
  readonly reset = input<ResetSummary | null>(null);

  protected readonly sessionTime = formatSessionTime;

  protected shiftLabel(summary: WhatIfSummary): string {
    const days = summary.endDateShiftDays;
    if (days === null) return '';
    if (days === 0) return 'Bằng lịch hiện tại';
    return days < 0 ? `Sớm hơn lịch hiện tại ${-days} ngày` : `Muộn hơn lịch hiện tại ${days} ngày`;
  }
}
