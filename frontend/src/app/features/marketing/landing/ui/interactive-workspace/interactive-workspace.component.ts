import {
  afterNextRender, ChangeDetectionStrategy, Component, DestroyRef, ElementRef,
  inject, model, signal,
} from '@angular/core';
import {
  ArrowRight, ChartColumn, ListChecks, BookOpen, Braces, CalendarDays, Check, ChevronRight, Clock, Database,
  GitBranch, Globe, Layers, Lock, LUCIDE_ICONS, LucideAngularModule, LucideIconProvider,
  Pause, Play, RotateCcw, Sparkles, Timer, TriangleAlert, Workflow,
} from 'lucide-angular';
import { DemoCreateComponent } from './demo-create/demo-create.component';
import { DemoProofComponent } from './demo-proof/demo-proof.component';
import { DemoReviewComponent } from './demo-review/demo-review.component';
import { DemoSession } from './shared/demo-session';
import { DemoRoadmapComponent } from './demo-roadmap/demo-roadmap.component';
import { DemoScheduleComponent } from './demo-schedule/demo-schedule.component';
import { DemoStudyComponent } from './demo-study/demo-study.component';

export type WorkspaceTab = 'create' | 'dag' | 'schedule' | 'pomodoro' | 'prove' | 'review';

@Component({
  selector: 'app-interactive-workspace',
  imports: [LucideAngularModule, DemoRoadmapComponent, DemoScheduleComponent, DemoStudyComponent, DemoCreateComponent, DemoProofComponent, DemoReviewComponent],
  providers: [DemoSession, {
    provide: LUCIDE_ICONS,
    multi: true,
    useValue: new LucideIconProvider({
      ArrowRight, ChartColumn, ListChecks, BookOpen, Braces, CalendarDays, Check, ChevronRight, Clock, Database,
      GitBranch, Globe, Layers, Lock, Pause, Play, RotateCcw, Sparkles, Timer, TriangleAlert, Workflow,
    }),
  }],
  templateUrl: './interactive-workspace.component.html',
  styleUrls: ['./shared/demo.scss', './interactive-workspace.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InteractiveWorkspaceComponent {
  readonly activeTab = model<WorkspaceTab>('create');
  readonly tabs = [
    { id: 'create', name: 'Tạo lộ trình', icon: 'sparkles' },
    { id: 'dag', name: 'Lộ trình', icon: 'git-branch' },
    { id: 'schedule', name: 'Thời khóa biểu', icon: 'calendar-days' },
    { id: 'pomodoro', name: 'Vào học', icon: 'timer' },
    { id: 'prove', name: 'Kiểm chứng', icon: 'list-checks' },
    { id: 'review', name: 'Đánh giá', icon: 'chart-column' },
  ] as const;
  readonly month = signal(false);
  readonly paused = signal(false);
  readonly playing = signal(false);
  private readonly element = inject(ElementRef<HTMLElement>).nativeElement;
  private readonly destroy = inject(DestroyRef);
  private visible = false;
  private interval?: ReturnType<typeof setInterval>;

  constructor() {
    this.destroy.onDestroy(() => clearInterval(this.interval));
    afterNextRender(() => {
      const motion = window.matchMedia?.('(prefers-reduced-motion: reduce)');
      const reduce = () => { if (motion?.matches) this.stop(); };
      reduce();
      motion?.addEventListener('change', reduce);
      const visibility = () => this.sync();
      document.addEventListener('visibilitychange', visibility);
      const observer = typeof IntersectionObserver === 'undefined' ? null :
        new IntersectionObserver(([entry]) => this.setVisible(entry.intersectionRatio >= 0.3), { threshold: 0.3 });
      observer?.observe(this.element);
      this.destroy.onDestroy(() => {
        observer?.disconnect();
        motion?.removeEventListener('change', reduce);
        document.removeEventListener('visibilitychange', visibility);
      });
    });
  }

  setVisible(value: boolean): void {
    this.visible = value;
    this.sync();
  }

  select(tab: WorkspaceTab): void {
    this.month.set(false);
    this.activeTab.set(tab);
    this.stop();
  }

  advanceTo(tab: WorkspaceTab): void {
    this.select(tab);
    if (this.element.getBoundingClientRect().top < 80) {
      this.element.scrollIntoView({ block: 'start', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
    }
  }

  stop(): void {
    this.paused.set(true);
    this.sync();
  }

  toggle(): void {
    this.paused.update(value => !value);
    this.sync();
  }

  private sync(): void {
    clearInterval(this.interval);
    this.playing.set(this.visible && !document.hidden && !this.paused());
    if (this.playing()) {
      this.interval = setInterval(() => {
        if (this.activeTab() === 'review' && !this.month()) {
          this.month.set(true);
          return;
        }
        this.month.set(false);
        const index = this.tabs.findIndex(tab => tab.id === this.activeTab());
        this.activeTab.set(this.tabs[(index + 1) % this.tabs.length].id);
      }, 8000);
    }
  }
}
