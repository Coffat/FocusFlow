import { ChangeDetectionStrategy, Component, inject, output, signal } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from './demo-session';

@Component({
  selector: 'ff-demo-schedule',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./demo.scss', './demo-schedule.component.scss'],
  template: `
    <div class="scene">
      <div class="canvas">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-5">
          <h3>Thời khóa biểu</h3>
          @if (!s.applied()) {
            <div class="segment">
              <button [attr.aria-pressed]="!s.draft()" (click)="s.draft.set(false)">Lịch hiện tại</button>
              <button [attr.aria-pressed]="s.draft()" (click)="s.draft.set(true)">
                <lucide-icon name="sparkles" [size]="14" /> Bản nháp AI
              </button>
            </div>
          }
        </div>
        <div class="week">
          <div class="days">
            @for (day of days; track day; let i = $index) {
              <b>Thứ {{ day }}</b>
              <button [attr.aria-pressed]="mobileDay() === i" (click)="mobileDay.set(i)">T{{ day }}</button>
            }
          </div>
          <div class="gridTime">
            @for (hour of [19,20,21,22]; track hour; let i = $index) {
              <div class="hour" [style.top.px]="i * 96"><small>{{ hour }}:00</small></div>
            }
            <div class="free"></div>
            @for (block of s.blocks(); track block.day) {
              <div class="block" [class.mobile]="mobileDay() === block.day"
                [class.draft]="s.draft() && block.day !== 0"
                [style.left.%]="block.day * 20"
                [style.transform]="'translateY(' + (block.start - 1140) * 1.6 + 'px)'"
                [style.height.px]="block.lesson.minutes * 1.6">
                <lucide-icon [name]="block.lesson.icon" [size]="16" />
                <strong>{{ block.lesson.title }}</strong>
                <span>{{ s.clock(block.start) }}–{{ s.clock(block.start + block.lesson.minutes) }}</span>
              </div>
            }
            @if (mobileDay() % 2) { <p>Chưa có phiên học</p> }
          </div>
        </div>
        <div class="flex flex-wrap gap-4 mt-4">
          <small class="row"><i></i>Giờ rảnh 19:00–21:30</small>
          <small class="row"><i class="solid"></i>Chính thức</small>
          @if (s.draft()) { <small class="row"><i class="draft"></i>Đề xuất</small> }
        </div>
      </div>
      <aside class="detail">
        <div class="eyebrow">Tuần này</div>
        <h4 aria-live="polite">{{ s.draft() ? 'Điều chỉnh lịch học' : 'Lịch chính thức' }}</h4>
        <div class="stats flex gap-8">
          <div><b>{{ s.blocks().length }}</b> phiên học</div>
          <div><b>{{ s.total() / 60 }}</b> giờ học</div>
        </div>
        @if (s.applied()) {
          <p class="row"><lucide-icon name="check" [size]="20" />Đã áp dụng lịch mới trong bản demo.</p>
          <button (click)="s.resetSchedule()"><lucide-icon name="rotate-ccw" [size]="15" />Đặt lại lịch mẫu</button>
          <button class="primary mt-auto" (click)="next.emit()">Vào học <lucide-icon name="arrow-right" [size]="17" /></button>
        } @else if (s.draft()) {
          <p>Thứ 4 bắt đầu sớm hơn 1 giờ. Thứ 6 bắt đầu muộn hơn 15 phút. Thứ 2 giữ nguyên.</p>
          <div class="notice">
            <b class="flex gap-2 items-center"><lucide-icon name="triangle-alert" [size]="17" />Vượt giờ rảnh 15 phút</b>
            <div class="my-2">Phiên thứ 6 kết thúc lúc 21:45, sau khung giờ rảnh của bạn.</div>
            <label class="flex gap-2 items-start cursor-pointer">
              <input type="checkbox" class="mt-1" [checked]="s.accepted()" (change)="s.accepted.set(confirmBox.checked)" #confirmBox />
              Tôi đồng ý học thêm 15 phút.
            </label>
          </div>
          <button class="primary mt-auto" [disabled]="!s.accepted()" (click)="s.apply()">Áp dụng vào lịch chính thức</button>
        } @else {
          <p>Các phiên học đều nằm trong giờ rảnh. Xem bản nháp để so sánh hai khung giờ được đề xuất thay đổi.</p>
          <button class="primary mt-auto" (click)="s.draft.set(true)">Xem bản nháp AI</button>
        }
      </aside>
    </div>
  `,
})
export class DemoScheduleComponent {
  readonly s = inject(DemoSession);
  readonly next = output<void>();
  readonly days = [2, 3, 4, 5, 6];
  readonly mobileDay = signal(4);
}
