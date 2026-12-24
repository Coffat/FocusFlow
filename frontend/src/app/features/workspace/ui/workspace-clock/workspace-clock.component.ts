import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';
import { Popover } from 'primeng/popover';
import {
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Coffee,
  ExternalLink,
  Minimize2,
  Pause,
  Play,
  RefreshCw,
  Square,
  Target,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import {
  NormalizedTaskResource,
  normalizeTaskResources,
} from '@shared/ui/task-resource-list/task-resource.utils';
import {
  BreakType,
  ClockSize,
  ClockStyleId,
  MilestoneContextSummary,
  StudySessionResponse,
  TaskResponse,
  TimerTabMode,
} from '../../models/workspace.model';
import { WorkspaceClockModesComponent } from '../workspace-clock-modes/workspace-clock-modes.component';

interface RulerTick {
  readonly index: number;
  readonly major: boolean;
}

export interface StudyQuote {
  readonly quote: string;
  readonly author: string;
}

export const STUDY_QUOTES: readonly StudyQuote[] = [
  {
    quote: 'Sự tập trung sâu là siêu năng lực trong nền kinh tế mới.',
    author: 'Cal Newport',
  },
  {
    quote: 'Bạn không vươn tới tầm cao của mục tiêu, bạn rơi xuống mức độ của hệ thống mình xây dựng.',
    author: 'James Clear',
  },
  {
    quote: 'Không phải chúng ta có ít thời gian, mà là chúng ta lãng phí quá nhiều.',
    author: 'Seneca',
  },
  {
    quote: 'Chất lượng không phải là một hành động, đó là một thói quen.',
    author: 'Aristotle',
  },
  {
    quote: 'Nếu bạn không thể giải thích điều gì một cách đơn giản, bạn chưa hiểu đủ sâu.',
    author: 'Richard Feynman',
  },
  {
    quote: 'Kỷ luật là cầu nối giữa mục tiêu và thành tựu.',
    author: 'Jim Rohn',
  },
  {
    quote: 'Học tập không bao giờ làm tâm trí mệt mỏi.',
    author: 'Leonardo da Vinci',
  },
  {
    quote: 'Hãy làm việc gì đó mỗi ngày giúp bạn tiến gần hơn một bước tới tương lai mình muốn.',
    author: 'Marcus Aurelius',
  },
  {
    quote: 'Đầu tư vào tri thức luôn mang lại lợi tức cao nhất.',
    author: 'Benjamin Franklin',
  },
  {
    quote: 'Việc lớn được tạo thành từ chuỗi những việc nhỏ được gom lại.',
    author: 'Vincent van Gogh',
  },
  {
    quote: 'Bí quyết để tiến về phía trước là bắt đầu ngay bây giờ.',
    author: 'Mark Twain',
  },
  {
    quote: 'Một giờ tập trung trọn vẹn đáng giá hơn cả ngày làm việc hời hợt.',
    author: 'Cal Newport',
  },
];

const RING_RADIUS = 114;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

const RULER_TICKS: readonly RulerTick[] = Array.from({ length: 29 }, (_, index) => ({
  index,
  major: index % 4 === 0,
}));

@Component({
  selector: 'ff-workspace-clock',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    NgTemplateOutlet,
    LucideAngularModule,
    Popover,
    TaskResourceListComponent,
    WorkspaceClockModesComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        BookOpen,
        CheckCircle2,
        ChevronDown,
        ChevronUp,
        Clock,
        Coffee,
        ExternalLink,
        Minimize2,
        Pause,
        Play,
        RefreshCw,
        Square,
        Target,
      }),
    },
  ],
  styleUrl: './workspace-clock.component.scss',
  templateUrl: './workspace-clock.component.html',
})
export class WorkspaceClockComponent {
  readonly activeTabMode = input.required<TimerTabMode>();
  readonly clockStyle = input<ClockStyleId>('ring');
  readonly clockSize = input.required<ClockSize>();
  readonly showSeconds = input.required<boolean>();
  readonly activeSession = input<StudySessionResponse | null>(null);
  readonly isRunning = input.required<boolean>();
  readonly isSubmitting = input.required<boolean>();
  readonly plannedMinutes = input.required<number>();
  readonly elapsedSeconds = input.required<number>();
  readonly remainingSeconds = input.required<number>();
  readonly progressPercentage = input.required<number>();
  readonly heartbeatStatus = input.required<'idle' | 'syncing' | 'synced' | 'offline' | 'error'>();
  readonly activeBreakType = input<BreakType | null>(null);
  readonly breakDurationMinutes = input<number>(5);
  readonly breakRemainingSeconds = input<number>(300);
  readonly isBreakRunning = input<boolean>(false);
  readonly breakProgressPercentage = input<number>(0);
  readonly canStartSession = input.required<boolean>();
  readonly selectedTaskCount = input<number>(0);
  readonly chooseTask = output<void>();
  readonly focusScore = input<number | null>(null);

  readonly activeTask = input<TaskResponse | null>(null);
  readonly milestoneContext = input<MilestoneContextSummary | null>(null);
  readonly completedPomodorosToday = input<number>(0);
  readonly focusMode = input<boolean>(false);
  readonly showModePicker = input(true);

  readonly selectTabMode = output<TimerTabMode>();
  readonly selectDuration = output<number>();
  readonly startSession = output<void>();
  readonly pauseSession = output<void>();
  readonly resumeSession = output<void>();
  readonly openFinalize = output<boolean>();
  readonly startBreak = output<{ type: BreakType; minutes: number }>();
  readonly pauseBreak = output<void>();
  readonly resumeBreak = output<void>();
  readonly stopBreak = output<void>();
  readonly exitFocusMode = output<void>();

  readonly rulerTicks = RULER_TICKS;
  readonly ringRadius = RING_RADIUS;
  readonly ringCircumference = RING_CIRCUMFERENCE;

  readonly selectedBreakType = signal<BreakType>('short');
  readonly selectedBreakMinutes = signal<number>(5);
  readonly showObjectiveDetails = signal<boolean>(false);
  readonly currentQuoteIndex = signal<number>(
    Math.floor(Math.random() * STUDY_QUOTES.length)
  );
  readonly currentQuote = computed<StudyQuote>(
    () => STUDY_QUOTES[this.currentQuoteIndex()]
  );

  constructor() {
    interval(60_000)
      .pipe(takeUntilDestroyed())
      .subscribe(() => {
        this.rotateQuote();
      });

    let prevSessionId: string | null | undefined;
    let prevTabMode: TimerTabMode | undefined;
    effect(() => {
      const sessionId = this.activeSession()?.id ?? null;
      const tabMode = this.activeTabMode();
      if (
        prevTabMode !== undefined &&
        (sessionId !== prevSessionId || tabMode !== prevTabMode)
      ) {
        untracked(() => this.rotateQuote());
      }
      prevSessionId = sessionId;
      prevTabMode = tabMode;
    });
  }

  readonly isSessionInProgress = computed(
    () => this.activeSession()?.status === 'IN_PROGRESS'
  );

  readonly activeTaskResources = computed<NormalizedTaskResource[]>(() =>
    normalizeTaskResources(this.activeTask()?.learning_resources)
  );

  readonly singleResource = computed<NormalizedTaskResource | null>(() => {
    const list = this.activeTaskResources();
    return list.length === 1 ? list[0] : null;
  });

  readonly hasMultipleResources = computed<boolean>(
    () => this.activeTaskResources().length > 1
  );

  readonly hasObjectiveDetails = computed<boolean>(() => {
    const task = this.activeTask();
    const milestone = this.milestoneContext();
    return Boolean(
      task?.description?.trim() ||
        milestone?.learningOutcomes?.length ||
        milestone?.completionCriteria?.trim()
    );
  });

  readonly durationPresets = computed<readonly number[]>(() =>
    this.activeTabMode() === 'mvs' ? [10, 15] : [25, 45, 60, 90]
  );

  readonly minCustomMinutes = computed(() => (this.activeTabMode() === 'mvs' ? 10 : 5));
  readonly maxCustomMinutes = computed(() => (this.activeTabMode() === 'mvs' ? 15 : 180));

  readonly displaySeconds = computed<number>(() => {
    const mode = this.activeTabMode();
    if (mode === 'break') {
      return this.activeBreakType()
        ? Math.max(0, this.breakRemainingSeconds())
        : Math.max(0, this.selectedBreakMinutes() * 60);
    }
    if (mode === 'stopwatch') {
      return Math.max(0, this.elapsedSeconds());
    }
    if (this.activeSession()) {
      return Math.max(0, this.remainingSeconds());
    }
    return Math.max(0, this.plannedMinutes() * 60);
  });

  readonly secondsString = computed(() =>
    String(this.displaySeconds() % 60).padStart(2, '0')
  );

  readonly formattedPrimaryTime = computed<string>(() => {
    const total = this.displaySeconds();
    if (this.activeTabMode() === 'stopwatch') {
      const hrs = Math.floor(total / 3600);
      const mins = Math.floor((total % 3600) / 60);
      const secs = total % 60;
      if (hrs > 0) {
        return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
      }
      return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }
    const mins = Math.floor(total / 60);
    const secs = total % 60;
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  });

  readonly formattedNoSecondsTime = computed<string>(() => {
    const total = this.displaySeconds();
    if (this.activeTabMode() === 'stopwatch') {
      const hrs = Math.floor(total / 3600);
      const mins = Math.floor((total % 3600) / 60);
      return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
    }
    const mins = Math.floor(total / 60);
    return `${String(mins).padStart(2, '0')} phút`;
  });

  readonly flipPrimaryBlock = computed<string>(() => {
    const total = this.displaySeconds();
    if (this.activeTabMode() === 'stopwatch') {
      const hrs = Math.floor(total / 3600);
      const mins = Math.floor((total % 3600) / 60);
      if (!this.showSeconds() || hrs > 0) {
        return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
      }
      return String(mins).padStart(2, '0');
    }
    return String(Math.floor(total / 60)).padStart(2, '0');
  });

  readonly activeProgress = computed<number>(() => {
    if (this.activeTabMode() === 'break') {
      return Math.min(100, Math.max(0, this.breakProgressPercentage()));
    }
    if (this.activeSession()) {
      return Math.min(100, Math.max(0, this.progressPercentage()));
    }
    return 0;
  });

  readonly ringDashOffset = computed<number>(
    () => RING_CIRCUMFERENCE * (1 - this.activeProgress() / 100)
  );

  readonly isCurrentlyTicking = computed<boolean>(() =>
    this.activeTabMode() === 'break' ? this.isBreakRunning() : this.isRunning()
  );

  readonly ringStatusLabel = computed<string>(() => {
    if (this.activeTabMode() === 'break') {
      if (!this.activeBreakType()) return 'Sẵn sàng';
      return this.isBreakRunning() ? 'Đang nghỉ' : 'Tạm dừng';
    }
    if (!this.activeSession()) return 'Sẵn sàng';
    return this.isRunning() ? 'Đang học' : 'Tạm dừng';
  });

  readonly ringStatusIcon = computed<string>(() => {
    if (this.activeTabMode() === 'break') {
      if (!this.activeBreakType()) return 'coffee';
      return this.isBreakRunning() ? 'coffee' : 'pause';
    }
    if (!this.activeSession()) return 'clock';
    return this.isRunning() ? 'play' : 'pause';
  });

  readonly ringStatusTextClass = computed<string>(() => {
    if (this.activeTabMode() === 'break') {
      return this.isBreakRunning()
        ? 'text-[var(--ws-accent,#246B4A)]'
        : 'text-[var(--ws-text-muted,#707972)]';
    }
    if (!this.activeSession()) {
      return 'text-[var(--ws-text-muted,#707972)]';
    }
    return this.isRunning()
      ? 'text-[var(--ws-accent,#246B4A)]'
      : 'text-amber-700';
  });

  readonly ringSubtitle = computed<string>(() => {
    if (this.activeTabMode() === 'break') {
      const breakType = this.activeBreakType() ?? this.selectedBreakType();
      return breakType === 'long' ? 'Nghỉ dài phục hồi' : 'Nghỉ ngắn thư giãn';
    }
    return `Phiên tập trung ${this.completedPomodorosToday() + 1} / 4`;
  });

  readonly clockModeCaption = computed<string>(() => {
    switch (this.activeTabMode()) {
      case 'mvs':
        return 'Minimum Viable Session';
      case 'stopwatch':
        return 'Đếm xuôi thời gian';
      case 'break':
        return this.activeBreakType() === 'long'
          ? 'Nghỉ dài phục hồi'
          : 'Nghỉ ngắn thư giãn';
      default:
        return 'Pomodoro Tập Trung';
    }
  });

  readonly heroDigitSizeClass = computed<string>(() =>
    this.clockSize() === 'lg'
      ? 'text-7xl sm:text-8xl'
      : 'text-6xl sm:text-7xl'
  );

  readonly flipDigitSizeClass = computed<string>(() =>
    this.clockSize() === 'lg'
      ? 'text-5xl sm:text-6xl'
      : 'text-4xl sm:text-5xl'
  );

  readonly heartbeatLabel = computed<string>(() => {
    switch (this.heartbeatStatus()) {
      case 'syncing':
        return 'Đang đồng bộ...';
      case 'offline':
        return 'Ngoại tuyến';
      case 'error':
        return 'Lỗi đồng bộ';
      default:
        return 'Đã đồng bộ';
    }
  });

  readonly heartbeatInlineClass = computed<string>(() => {
    switch (this.heartbeatStatus()) {
      case 'offline':
        return 'text-amber-700';
      case 'error':
        return 'text-[var(--ws-danger,#ba1a1a)]';
      default:
        return 'text-[var(--ws-text-muted,#707972)]';
    }
  });

  readonly heartbeatDotClass = computed<string>(() => {
    switch (this.heartbeatStatus()) {
      case 'syncing':
        return 'bg-[var(--ws-text-muted,#707972)] animate-pulse';
      case 'offline':
        return 'bg-amber-500';
      case 'error':
        return 'bg-[var(--ws-danger,#ba1a1a)]';
      case 'synced':
        return 'bg-[var(--ws-accent,#246B4A)]';
      default:
        return 'bg-[var(--ws-text-muted,#707972)]';
    }
  });

  onCustomDurationChange(rawValue: string): void {
    const parsed = Number(rawValue);
    if (Number.isNaN(parsed)) return;
    const min = this.minCustomMinutes();
    const max = this.maxCustomMinutes();
    const clamped = Math.min(max, Math.max(min, Math.round(parsed)));
    this.selectDuration.emit(clamped);
  }

  selectBreakPreset(type: BreakType, minutes: number): void {
    this.selectedBreakType.set(type);
    this.selectedBreakMinutes.set(minutes);
  }

  toggleObjectiveDetails(): void {
    this.showObjectiveDetails.update((prev) => !prev);
  }

  rotateQuote(): void {
    if (STUDY_QUOTES.length <= 1) return;
    this.currentQuoteIndex.update((current) => {
      const offset = 1 + Math.floor(Math.random() * (STUDY_QUOTES.length - 1));
      return (current + offset) % STUDY_QUOTES.length;
    });
  }
}
