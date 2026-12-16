import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import { evaluateTakeawayCheck } from '../../../core/services/workspace-session.service';

export const lessons = [
  { title: 'Nền tảng HTTP', icon: 'globe', goal: 'Theo dấu một yêu cầu từ trình duyệt đến máy chủ.', source: 'MDN · HTTP', minutes: 45 },
  { title: 'SQL và chỉ mục', icon: 'database', goal: 'Đọc kế hoạch truy vấn và chọn chỉ mục phù hợp.', source: 'PostgreSQL · Indexes', minutes: 60 },
  { title: 'Thiết kế REST API', icon: 'braces', goal: 'Thiết kế tài nguyên và mã phản hồi cho API quản lý bài học.', source: 'FastAPI · Tutorial', minutes: 60 },
  { title: 'Kiến trúc sạch', icon: 'layers', goal: 'Tách logic nghiệp vụ khỏi cơ sở dữ liệu bằng cách thiết kế cổng giao tiếp và bộ chuyển đổi.', source: 'Clean Architecture · Chương 22', minutes: 90 },
  { title: 'Tác vụ nền', icon: 'workflow', goal: 'Đưa tác vụ gửi email vào hàng đợi và xử lý khi có lỗi.', source: 'Taskiq · Getting started', minutes: 90 },
] as const;

export function clock(minutes: number): string {
  return [Math.floor(minutes / 60), minutes % 60].map(n => String(n).padStart(2, '0')).join(':');
}

@Injectable()
export class DemoSession {
  readonly lessons = lessons;
  readonly goal = signal('Trở thành Backend Developer');
  readonly foundation = signal(true);
  readonly approved = signal(false);
  readonly selected = signal(3);
  readonly lesson = computed(() => lessons[this.selected()]);
  readonly completed = signal(false);
  readonly progress = computed(() => this.completed() ? 80 : 60);
  readonly accepted = signal(false);
  readonly applied = signal(false);
  readonly draft = signal(true);
  readonly blocks = computed(() => [
    { day: 0, lesson: lessons[2], start: 1170 },
    { day: 2, lesson: lessons[3], start: this.draft() || this.applied() ? 1140 : 1200 },
    { day: 4, lesson: lessons[4], start: this.draft() || this.applied() ? 1215 : 1200 },
  ]);
  readonly total = computed(() => this.blocks().reduce((sum, b) => sum + b.lesson.minutes, 0));
  readonly clock = clock;
  readonly duration = signal(25);
  readonly seconds = signal(1500);
  readonly time = computed(() => clock(this.seconds()));
  readonly running = signal(false);
  readonly started = signal(false);
  readonly reviewing = signal(false);
  readonly notes = signal('');
  readonly takeaway = signal('');
  readonly check = computed(() => evaluateTakeawayCheck(this.takeaway()));
  readonly confidence = signal(0);
  readonly enough = signal('Vừa đủ');
  readonly difficulty = signal(3);
  readonly focus = signal(4);
  private interval?: ReturnType<typeof setInterval>;
  private remaining = 1500000;
  private end = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => clearInterval(this.interval));
  }

  apply(): void {
    if (!this.accepted() || !this.draft()) return;
    this.applied.set(true);
    this.draft.set(false);
  }

  resetSchedule(): void {
    this.applied.set(false);
    this.accepted.set(false);
    this.draft.set(true);
  }

  toggle(): void {
    if (this.running()) {
      this.pause();
    } else if (this.seconds() && !this.completed() && !this.reviewing()) {
      this.started.set(true);
      this.running.set(true);
      this.end = Date.now() + this.remaining;
      this.interval = setInterval(() => this.tick(), 250);
    }
  }

  private tick(): void {
    this.remaining = Math.max(0, this.end - Date.now());
    this.seconds.set(Math.ceil(this.remaining / 1000));
    if (!this.remaining) {
      clearInterval(this.interval);
      this.running.set(false);
      this.reviewing.set(true);
    }
  }

  private pause(): void {
    if (this.running()) this.tick();
    clearInterval(this.interval);
    this.running.set(false);
  }

  reset(minutes = this.duration()): void {
    if (this.completed()) {
      this.notes.set('');
      this.takeaway.set('');
      this.confidence.set(0);
      this.enough.set('Vừa đủ');
      this.difficulty.set(3);
      this.focus.set(4);
    }
    this.pause();
    this.duration.set(minutes);
    this.seconds.set(minutes * 60);
    this.remaining = minutes * 60000;
    this.started.set(false);
    this.reviewing.set(false);
    this.completed.set(false);
  }

  review(): void {
    if (!this.started()) return;
    this.pause();
    this.reviewing.set(true);
  }

  finish(): void {
    if (!this.reviewing() || !this.check().isValid || !this.confidence()) return;
    this.completed.set(true);
    this.reviewing.set(false);
  }
}
