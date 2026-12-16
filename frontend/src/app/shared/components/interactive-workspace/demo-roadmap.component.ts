import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from './demo-session';

@Component({
  selector: 'ff-demo-roadmap',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./demo.scss', './demo-roadmap.component.scss'],
  template: `
    <div class="scene">
      <div class="canvas">
        <div class="flex items-center justify-between gap-3">
          <div>
            <div class="eyebrow mb-2">Lộ trình học tập</div>
            <h3 class="wrap-anywhere">{{ s.goal().trim() || 'Lộ trình Backend' }}</h3>
          </div>
          <div class="progress">
            <b>{{ s.progress() }}%</b>
            <div><i [style.width.%]="s.progress()"></i></div>
          </div>
        </div>
        <div class="map">
          <svg viewBox="0 0 600 400" preserveAspectRatio="none" aria-hidden="true">
            <path pathLength="1" d="M300 50V85Q300 100 285 100H165Q150 100 150 115V150 M300 50V85Q300 100 315 100H435Q450 100 450 115V150"/>
            <path pathLength="1" d="M150 150V185Q150 200 165 200H285Q300 200 300 215V250 M450 150V185Q450 200 435 200H315Q300 200 300 215V250"/>
            <path class="last" [class.ready]="s.completed()" d="M300 250V350"/>
          </svg>
          @for (item of s.lessons; track item.title; let i = $index) {
            @let done = i < 3 || (i === 3 && s.completed());
            @let locked = i === 4 && !s.completed();
            <button [class.locked]="locked" [attr.aria-pressed]="s.selected() === i"
              (click)="s.selected.set(i)" [style.animation-delay.ms]="i * 85">
              <span><lucide-icon [name]="item.icon" [size]="19" /></span>
              <div>
                {{ item.title }}
                <small>{{ done ? 'Đã hoàn thành' : locked ? 'Chưa mở khóa' : i === 4 ? 'Sẵn sàng' : 'Đang học' }}</small>
              </div>
              @if (done || locked) {
                <lucide-icon class="state" [name]="done ? 'check' : 'lock'" [size]="14" />
              } @else { <i class="dot"></i> }
            </button>
          }
        </div>
      </div>
      <aside class="detail">
        @for (lesson of [s.lesson()]; track lesson.title) {
          <div class="flex items-center justify-between">
            <div class="eyebrow">Bài học 0{{ s.selected() + 1 }} / 05</div>
            <small class="row"><lucide-icon name="clock" [size]="15" />{{ lesson.minutes }} phút</small>
          </div>
          <div class="intro">
            <span><lucide-icon [name]="lesson.icon" [size]="26" /></span>
            <h4 class="mt-4 mb-2">{{ lesson.title }}</h4>
            <p>{{ s.selected() === 0 && !s.foundation() ? 'Thực hành gửi yêu cầu HTTP đầu tiên và đọc phản hồi trả về.' : lesson.goal }}</p>
          </div>
          <div class="resource">
            <lucide-icon name="book-open" [size]="19" />
            <div><small>Tài liệu tham khảo</small>{{ lesson.source }}</div>
          </div>
          <div>
            <b>{{ s.selected() === 4 && !s.completed() ? 'Bài học tiên quyết' : 'Phiên học' }}</b>
            <p class="mt-1">
              @if (s.selected() === 4 && !s.completed()) {
                Hoàn thành Kiến trúc sạch để mở khóa.
              } @else if (s.selected() < 2) {
                Đã học {{ lesson.minutes }} phút tuần trước
              } @else {
                @let block = s.blocks()[s.selected() - 2];
                Thứ {{ block.day + 2 }} · {{ s.clock(block.start) }} – {{ s.clock(block.start + lesson.minutes) }}
                {{ s.draft() && s.selected() > 2 ? '· Dự kiến' : '' }}
              }
            </p>
          </div>
        }
        <button class="primary mt-auto" (click)="next.emit()">Xem thời khóa biểu <lucide-icon name="arrow-right" [size]="17" /></button>
      </aside>
    </div>
  `,
})
export class DemoRoadmapComponent {
  readonly s = inject(DemoSession);
  readonly next = output<void>();
}
