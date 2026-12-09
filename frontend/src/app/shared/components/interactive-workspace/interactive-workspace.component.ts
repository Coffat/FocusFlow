import { isPlatformBrowser } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  PLATFORM_ID,
  computed,
  inject,
  model,
  signal,
} from '@angular/core';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookOpen,
  CalendarClock,
  CalendarRange,
  Check,
  CheckCheck,
  ChevronRight,
  CircleCheck,
  CircleDot,
  Database,
  Flame,
  GitBranch,
  LUCIDE_ICONS,
  Lock,
  LucideAngularModule,
  LucideIconProvider,
  Pause,
  PenLine,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Timer,
} from 'lucide-angular';

export type WorkspaceTab = 'dag' | 'schedule' | 'pomodoro';
export type DagNodeId = 'indexing' | 'hexagonal' | 'outbox';
export type DagNodeStatus = 'COMPLETED' | 'IN_PROGRESS' | 'PENDING';

export interface DagNodeDetail {
  readonly id: DagNodeId;
  readonly title: string;
  readonly status: DagNodeStatus;
  readonly statusLabel: string;
  readonly effortMinutes: number;
  readonly effortLabel: string;
  readonly sessionSummary: string;
  readonly prerequisiteLabel: string;
  readonly dagValidatorStatus: string;
  readonly ragSourceTitle: string;
  readonly ragChunkId: string;
  readonly ragExcerpt: string;
  readonly gateChecks: readonly {
    readonly tier: string;
    readonly label: string;
    readonly detail: string;
  }[];
}

export interface ScheduleDiffBlock {
  readonly id: string;
  readonly daySlot: string;
  readonly title: string;
  readonly durationLabel: string;
  readonly beforeLabel: string;
  readonly afterLabel: string;
  readonly isSoftOverflow?: boolean;
  readonly badgeLabel: string;
}

@Component({
  selector: 'app-interactive-workspace',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowRight,
        Award,
        BookOpen,
        CalendarClock,
        CalendarRange,
        Check,
        CheckCheck,
        ChevronRight,
        CircleCheck,
        CircleDot,
        Database,
        Flame,
        GitBranch,
        Lock,
        Pause,
        PenLine,
        Play,
        RotateCcw,
        ShieldCheck,
        Sparkles,
        Timer,
      }),
    },
  ],
  templateUrl: './interactive-workspace.component.html',
  styleUrl: './interactive-workspace.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InteractiveWorkspaceComponent {
  private static readonly TAB_ORDER: readonly WorkspaceTab[] = ['dag', 'schedule', 'pomodoro'];
  private static readonly AUTO_PLAY_INTERVAL_MS = 6000;
  private static readonly TIMER_POLL_INTERVAL_MS = 250;
  private static readonly POMODORO_DURATION_MS = 25 * 60 * 1000;
  private static readonly MVS_DURATION_MS = 15 * 60 * 1000;
  static readonly MIN_TAKEAWAY_CHARS = 20;

  private readonly destroyRef = inject(DestroyRef);
  private readonly platformId = inject(PLATFORM_ID);

  readonly activeTab = model<WorkspaceTab>('dag');
  readonly isAutoPlayPaused = signal<boolean>(false);
  readonly isHovering = signal<boolean>(false);

  // Tab 1: Learning Path State
  readonly selectedDagNodeId = signal<DagNodeId>('hexagonal');
  readonly dagNodes: readonly DagNodeDetail[] = [
    {
      id: 'indexing',
      title: 'Tối ưu chỉ mục & Truy vấn Cơ sở dữ liệu',
      status: 'COMPLETED',
      statusLabel: 'Hoàn thành',
      effortMinutes: 60,
      effortLabel: '60 phút',
      sessionSummary: '2 phiên',
      prerequisiteLabel: 'Bài mở đầu — Không yêu cầu bài học trước đó',
      dagValidatorStatus: 'Thứ tự học hợp lệ (Đã hoàn tất)',
      ragSourceTitle: 'Tài liệu Tối ưu Truy vấn & Đọc kế hoạch thực thi',
      ragChunkId: 'Mục #104',
      ragExcerpt:
        'Ưu tiên chỉ mục kết hợp theo thứ tự chọn lọc của người dùng và chỉ mục bộ lọc cho các tác vụ đang chờ xử lý.',
      gateChecks: [
        { tier: 'Bước 1', label: 'Thời lượng hợp lý (30–120p)', detail: '60 phút nằm trong ngưỡng tập trung tốt' },
        { tier: 'Bước 2', label: 'Thứ tự bài học chuẩn xác', detail: 'Không trùng lặp hay đảo ngược kiến thức' },
        { tier: 'Bước 3', label: 'Phù hợp trình độ hiện tại', detail: 'Khớp tài liệu tham khảo & tiêu chí đạt' },
      ],
    },
    {
      id: 'hexagonal',
      title: 'Thiết kế Kiến trúc Sạch & Giao tiếp Module',
      status: 'IN_PROGRESS',
      statusLabel: 'Đang học',
      effortMinutes: 90,
      effortLabel: '90 phút',
      sessionSummary: 'Đang học',
      prerequisiteLabel: 'Cần xong trước: Tối ưu chỉ mục & Truy vấn Cơ sở dữ liệu (Đã xong)',
      dagValidatorStatus: 'Thứ tự học hợp lệ (Đã mở khóa an toàn)',
      ragSourceTitle: 'Ghi chú Kiến trúc Sạch & Tách lớp Nghiệp vụ',
      ragChunkId: 'Mục #218',
      ragExcerpt:
        'Giữ phần nghiệp vụ cốt lõi độc lập với giao diện và cơ sở dữ liệu, giao tiếp qua các cổng chuẩn hóa để dễ kiểm thử.',
      gateChecks: [
        { tier: 'Bước 1', label: 'Thời lượng hợp lý (30–120p)', detail: '90 phút phù hợp một khối học sâu' },
        { tier: 'Bước 2', label: 'Thứ tự bài học chuẩn xác', detail: 'Tiếp nối tự nhiên sau phần nền tảng dữ liệu' },
        { tier: 'Bước 3', label: 'Phù hợp trình độ hiện tại', detail: 'Khớp hồ sơ năng lực hiện tại của bạn' },
      ],
    },
    {
      id: 'outbox',
      title: 'Xử lý Tác vụ Nền & Đảm bảo Tin cậy',
      status: 'PENDING',
      statusLabel: 'Chưa mở khóa',
      effortMinutes: 90,
      effortLabel: '90 phút',
      sessionSummary: 'Đang khóa — chờ xong bài trước',
      prerequisiteLabel: 'Chờ hoàn tất: Thiết kế Kiến trúc Sạch & Giao tiếp Module',
      dagValidatorStatus: 'Đang khóa — cần hoàn thành bài học tiên quyết',
      ragSourceTitle: 'Hướng dẫn Xử lý Tác vụ Bất đồng bộ & Hàng đợi',
      ragChunkId: 'Mục #309',
      ragExcerpt:
        'Lưu sự kiện xử lý đồng bộ với dữ liệu chính và chống chạy trùng lặp khi hệ thống thử lại.',
      gateChecks: [
        { tier: 'Bước 1', label: 'Thời lượng hợp lý (30–120p)', detail: '90 phút nằm trong ngưỡng hợp lý' },
        { tier: 'Bước 2', label: 'Thứ tự bài học chuẩn xác', detail: 'Đang chờ hoàn tất bài học tiên quyết' },
        { tier: 'Bước 3', label: 'Phù hợp trình độ hiện tại', detail: 'Chỉ mở khóa sau khi nắm vững phần trước' },
      ],
    },
  ];

  readonly selectedDagNode = computed<DagNodeDetail>(
    () => this.dagNodes.find((node) => node.id === this.selectedDagNodeId()) ?? this.dagNodes[1]
  );

  // Tab 2: Schedule Proposal State
  readonly proposalApplied = signal<boolean>(false);
  readonly scheduleDiffBlocks: readonly ScheduleDiffBlock[] = [
    {
      id: 'mon-block',
      daySlot: 'T2 • 19:30–20:30',
      title: 'Tối ưu chỉ mục & Truy vấn Cơ sở dữ liệu',
      durationLabel: '60 phút',
      beforeLabel: 'Lịch hiện tại: 19:30–20:30',
      afterLabel: 'Giữ nguyên (Đã hoàn tất 2 phiên)',
      badgeLabel: 'Không đổi',
    },
    {
      id: 'wed-block',
      daySlot: 'T4 • 19:30–21:00',
      title: 'Thiết kế Kiến trúc Sạch & Giao tiếp Module',
      durationLabel: '90 phút',
      beforeLabel: 'Lịch hiện tại: Chưa xếp giờ',
      afterLabel: 'Đề xuất: Khối học sâu 90 phút',
      badgeLabel: 'Mới (Bản nháp)',
    },
    {
      id: 'fri-block',
      daySlot: 'T6 • 20:15–21:45',
      title: 'Xử lý Tác vụ Nền & Đảm bảo Tin cậy',
      durationLabel: '90 phút',
      beforeLabel: 'Lịch hiện tại: 20:00–21:30',
      afterLabel: 'Đề xuất: 20:15–21:45 (+15 phút sau mốc 21:30)',
      isSoftOverflow: true,
      badgeLabel: 'Vượt nhẹ +15p',
    },
  ];

  // Tab 3: Timestamp-based Pomodoro / MVS & TakeawayGuard (OS-01)
  readonly isMvsMode = signal<boolean>(false);
  readonly sessionDurationMs = computed<number>(() =>
    this.isMvsMode()
      ? InteractiveWorkspaceComponent.MVS_DURATION_MS
      : InteractiveWorkspaceComponent.POMODORO_DURATION_MS
  );
  readonly isTimerRunning = signal<boolean>(false);
  readonly sessionCompleted = signal<boolean>(false);

  private targetEndTimeMs: number | null = null;
  private remainingMsWhenPaused: number = InteractiveWorkspaceComponent.POMODORO_DURATION_MS;
  private readonly remainingMs = signal<number>(InteractiveWorkspaceComponent.POMODORO_DURATION_MS);

  readonly timerSeconds = computed<number>(() => Math.max(0, Math.ceil(this.remainingMs() / 1000)));
  readonly formattedTime = computed<string>(() => {
    const totalSecs = this.timerSeconds();
    const mins = Math.floor(totalSecs / 60);
    const secs = totalSecs % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  });

  readonly scratchpadNote = signal<string>(
    'Domain layer thuần Python, không import SQLAlchemy hay FastAPI; mọi I/O đi qua Port.'
  );
  readonly takeawayLength = computed<number>(() => this.scratchpadNote().trim().length);
  readonly minTakeawayChars = InteractiveWorkspaceComponent.MIN_TAKEAWAY_CHARS;
  readonly canCompleteSession = computed<boolean>(
    () => this.takeawayLength() >= InteractiveWorkspaceComponent.MIN_TAKEAWAY_CHARS
  );

  readonly isEffectiveAutoPlayPaused = computed<boolean>(
    () => this.isAutoPlayPaused() || this.isHovering() || this.isTimerRunning()
  );

  private timerInterval: ReturnType<typeof setInterval> | null = null;
  private autoPlayInterval: ReturnType<typeof setInterval> | null = null;

  constructor() {
    this.syncAutoPlayTimer();

    this.destroyRef.onDestroy(() => {
      this.pauseTimer();
      this.clearAutoPlayInterval();
    });
  }

  onShellMouseEnter(): void {
    this.isHovering.set(true);
    this.clearAutoPlayInterval();
  }

  onShellMouseLeave(): void {
    this.isHovering.set(false);
    this.syncAutoPlayTimer();
  }

  setTab(tab: WorkspaceTab): void {
    this.activeTab.set(tab);
    this.pauseAutoPlayManually();
  }

  toggleAutoPlay(): void {
    this.isAutoPlayPaused.update((paused) => !paused);
    this.syncAutoPlayTimer();
  }

  selectDagNode(nodeId: DagNodeId): void {
    this.selectedDagNodeId.set(nodeId);
    this.pauseAutoPlayManually();
  }

  applyProposal(): void {
    this.proposalApplied.set(true);
    this.pauseAutoPlayManually();
  }

  resetProposal(): void {
    this.proposalApplied.set(false);
    this.pauseAutoPlayManually();
  }

  setMvsMode(mvs: boolean): void {
    this.pauseTimer();
    this.isMvsMode.set(mvs);
    const fullMs = mvs
      ? InteractiveWorkspaceComponent.MVS_DURATION_MS
      : InteractiveWorkspaceComponent.POMODORO_DURATION_MS;
    this.remainingMsWhenPaused = fullMs;
    this.remainingMs.set(fullMs);
    this.sessionCompleted.set(false);
    this.pauseAutoPlayManually();
  }

  toggleTimer(): void {
    if (this.isTimerRunning()) {
      this.pauseTimer();
    } else {
      this.startTimer();
    }
  }

  startTimer(): void {
    if (this.timerInterval) {
      return;
    }
    if (this.remainingMsWhenPaused <= 0) {
      const fullMs = this.sessionDurationMs();
      this.remainingMsWhenPaused = fullMs;
      this.remainingMs.set(fullMs);
    }

    this.targetEndTimeMs = Date.now() + this.remainingMsWhenPaused;
    this.isTimerRunning.set(true);
    this.pauseAutoPlayManually();
    this.sessionCompleted.set(false);
    this.syncRemainingFromClock();

    if (isPlatformBrowser(this.platformId)) {
      this.timerInterval = setInterval(() => {
        this.syncRemainingFromClock();
      }, InteractiveWorkspaceComponent.TIMER_POLL_INTERVAL_MS);
    }
  }

  pauseTimer(): void {
    if (this.targetEndTimeMs !== null) {
      const remaining = Math.max(0, this.targetEndTimeMs - Date.now());
      this.remainingMsWhenPaused = remaining;
      this.remainingMs.set(remaining);
      this.targetEndTimeMs = null;
    }
    this.isTimerRunning.set(false);
    if (this.timerInterval) {
      clearInterval(this.timerInterval);
      this.timerInterval = null;
    }
  }

  resetTimer(): void {
    this.pauseTimer();
    const fullMs = this.sessionDurationMs();
    this.remainingMsWhenPaused = fullMs;
    this.remainingMs.set(fullMs);
    this.sessionCompleted.set(false);
  }

  completeSession(): void {
    if (!this.canCompleteSession()) {
      return;
    }
    this.pauseTimer();
    this.sessionCompleted.set(true);
  }

  onScratchpadInput(event: Event): void {
    const target = event.target;
    let nextValue: string | null = null;
    if (target instanceof HTMLTextAreaElement) {
      nextValue = target.value;
    } else if (target && typeof target === 'object' && 'value' in target && typeof target.value === 'string') {
      nextValue = target.value;
    }

    if (nextValue !== null) {
      this.scratchpadNote.set(nextValue);
      this.pauseAutoPlayManually();
      if (nextValue.trim().length < InteractiveWorkspaceComponent.MIN_TAKEAWAY_CHARS) {
        this.sessionCompleted.set(false);
      }
    }
  }

  scrollTo(elementId: string, event?: Event): void {
    if (event) {
      event.preventDefault();
    }
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }
    const element = document.getElementById(elementId);
    if (element && typeof element.scrollIntoView === 'function') {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  private advanceTab(): void {
    const currentIndex = InteractiveWorkspaceComponent.TAB_ORDER.indexOf(this.activeTab());
    const nextIndex = (currentIndex + 1) % InteractiveWorkspaceComponent.TAB_ORDER.length;
    this.activeTab.set(InteractiveWorkspaceComponent.TAB_ORDER[nextIndex]);
  }

  private syncRemainingFromClock(): void {
    if (this.targetEndTimeMs === null) {
      return;
    }
    const remaining = Math.max(0, this.targetEndTimeMs - Date.now());
    this.remainingMs.set(remaining);
    if (remaining <= 0) {
      this.remainingMsWhenPaused = 0;
      this.targetEndTimeMs = null;
      this.isTimerRunning.set(false);
      if (this.timerInterval) {
        clearInterval(this.timerInterval);
        this.timerInterval = null;
      }
    }
  }

  private pauseAutoPlayManually(): void {
    this.isAutoPlayPaused.set(true);
    this.clearAutoPlayInterval();
  }

  private syncAutoPlayTimer(): void {
    if (!isPlatformBrowser(this.platformId) || this.isEffectiveAutoPlayPaused()) {
      this.clearAutoPlayInterval();
      return;
    }
    if (!this.autoPlayInterval) {
      this.autoPlayInterval = setInterval(() => {
        this.advanceTab();
      }, InteractiveWorkspaceComponent.AUTO_PLAY_INTERVAL_MS);
    }
  }

  private clearAutoPlayInterval(): void {
    if (this.autoPlayInterval) {
      clearInterval(this.autoPlayInterval);
      this.autoPlayInterval = null;
    }
  }
}
