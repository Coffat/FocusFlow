import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  OnInit,
  afterNextRender,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PanelLeftOpen,
  RefreshCw,
  ShieldAlert,
  StickyNote,
} from 'lucide-angular';
import { HasPendingChanges } from '@core/guards/pending-changes.guard';
import { AppToastService } from '@core/services/app-toast.service';
import { WorkspaceSessionService } from '@core/services/workspace-session.service';
import { ButtonDirective } from '@shared/ui/button/button.directive';
import { ErrorStateComponent } from '@shared/ui/error-state/error-state.component';
import { AmbientAudioService } from '@core/services/ambient-audio.service';
import { WorkspaceStudioStore } from '../../data/workspace-studio.store';
import {
  BreakType,
  FinalizeSessionRequest,
  SessionMode,
  StickyNoteColor,
  TaskResponse,
  TimerTabMode,
} from '../../models/workspace.model';
import { WorkspaceClockModesComponent } from '../../ui/workspace-clock-modes/workspace-clock-modes.component';
import { WorkspaceClockComponent } from '../../ui/workspace-clock/workspace-clock.component';
import { WorkspaceFinalizeModalComponent } from '../../ui/dialogs/workspace-finalize-modal/workspace-finalize-modal.component';
import { WorkspaceLeftPanelComponent } from '../../ui/workspace-left-panel/workspace-left-panel.component';
import { WorkspaceSceneBackdropComponent } from '../../ui/workspace-scene-backdrop/workspace-scene-backdrop.component';
import { WorkspaceStickyNoteCardComponent } from '../../ui/workspace-sticky-note-card/workspace-sticky-note-card.component';
import { WorkspaceStickyNotesPanelComponent } from '../../ui/workspace-sticky-notes-panel/workspace-sticky-notes-panel.component';
import { WorkspaceToolPanelComponent } from '../../ui/workspace-tool-panel/workspace-tool-panel.component';

@Component({
  selector: 'app-workspace',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './workspace.component.scss',
  imports: [
    NgTemplateOutlet,
    RouterLink,
    LucideAngularModule,
    ButtonDirective,
    ErrorStateComponent,
    WorkspaceSceneBackdropComponent,
    WorkspaceLeftPanelComponent,
    WorkspaceToolPanelComponent,
    WorkspaceClockComponent,
    WorkspaceClockModesComponent,
    WorkspaceStickyNoteCardComponent,
    WorkspaceStickyNotesPanelComponent,
    WorkspaceFinalizeModalComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowLeft,
        CheckCircle2,
        PanelLeftOpen,
        RefreshCw,
        ShieldAlert,
        StickyNote,
      }),
    },
  ],
  templateUrl: './workspace.component.html',
})
export class WorkspaceComponent implements OnInit, HasPendingChanges {
  readonly sessionService = inject(WorkspaceSessionService);
  readonly studioStore = inject(WorkspaceStudioStore);
  readonly audioService = inject(AmbientAudioService);

  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly injector = inject(Injector);
  private readonly taskPanel = viewChild<ElementRef<HTMLElement>>('taskPanel');
  private readonly destroyRef = inject(DestroyRef);
  private readonly titleService = inject(Title);
  private readonly appToast = inject(AppToastService);

  private readonly originalTitle = this.titleService.getTitle();
  private lastChimeTick = this.sessionService.timerCompletedTick();
  private lastHydratedSessionId: string | null = null;

  // Setup & UI state
  readonly preferredTaskId = signal<string | null>(null);
  readonly selectedTaskIds = signal<string[]>([]);
  readonly activeTabMode = signal<TimerTabMode>('pomodoro');
  readonly plannedMinutes = signal<number>(this.studioStore.defaultPomodoroMinutes() || 25);
  readonly mobileLeftOpen = signal<boolean>(false);
  readonly isMobileDialogViewport = signal<boolean>(
    typeof window !== 'undefined' && window.innerWidth < 1024
  );
  readonly togglingTaskId = signal<string | null>(null);
  readonly switchTaskWarning = signal<string | null>(null);
  readonly floatingEditingNoteId = signal<string | null>(null);

  readonly activeTask = this.sessionService.activeFocusTask;
  readonly milestoneContext = this.sessionService.milestoneContext;
  protected readonly isInitialLoading = computed(
    () => this.sessionService.isLoading() && !this.sessionService.todayFocus()
  );

  // Finalize modal state
  readonly finalizeModalOpen = signal<boolean>(false);
  readonly isEarlyStop = signal<boolean>(false);

  readonly isDarkScene = computed<boolean>(() => {
    return this.studioStore.isDarkSurface();
  });

  readonly showNotesRegion = computed<boolean>(
    () =>
      !this.studioStore.focusMode() &&
      (this.studioStore.notesPanelOpen() ||
        this.studioStore.undoNotice() !== null ||
        this.studioStore.isScratchpadOverLimit())
  );

  readonly canStartSession = computed<boolean>(() => this.selectedTaskIds().length > 0);

  readonly finalizeErrorMessage = computed<string | null>(() =>
    this.finalizeModalOpen() ? (this.sessionService.errorState()?.message ?? null) : null
  );

  constructor() {
    // 1. Tab Title Timer
    effect(() => {
      const show = this.studioStore.showInTabTitle();
      const running = this.sessionService.isRunning();
      const breakRunning = this.sessionService.isBreakRunning();
      const sessionTime = this.sessionService.formattedTime();
      const breakTime = this.sessionService.breakFormattedTime();

      if (show && breakRunning) {
        this.titleService.setTitle(`${breakTime} (Nghỉ) • FocusFlow`);
      } else if (show && running) {
        this.titleService.setTitle(`${sessionTime} • FocusFlow`);
      } else {
        this.titleService.setTitle(this.originalTitle);
      }
    });

    // 2. Completion Chime
    effect(() => {
      const tick = this.sessionService.timerCompletedTick();
      if (tick > this.lastChimeTick) {
        this.lastChimeTick = tick;
        if (this.audioService.chimeEnabled()) {
          this.audioService.playCompletionChime();
        }
      }
    });

    // 3. Scratchpad Sync Bridge (Server -> Local Sticky Notes)
    effect(() => {
      const active = this.sessionService.activeSession();
      if (!active) {
        this.lastHydratedSessionId = null;
        return;
      }

      const raw = active.scratchpad_content;
      if (
        raw &&
        raw.trim().length > 0 &&
        this.lastHydratedSessionId !== active.id
      ) {
        this.lastHydratedSessionId = active.id;
        const currentSerialized = untracked(() =>
          this.studioStore.serializeNotesForScratchpad()
        );
        if (currentSerialized !== raw) {
          untracked(() => this.studioStore.hydrateNotesFromScratchpad(raw));
        }
      }
    });

    // 4. Scratchpad Sync Bridge (Local Sticky Notes -> Session Heartbeat)
    effect(() => {
      this.studioStore.notes();
      const activeSessionId = this.sessionService.sessionId();
      if (!activeSessionId) {
        return;
      }

      const serialized = this.studioStore.serializeNotesForScratchpad();
      const currentScratchpad = untracked(() => this.sessionService.scratchpadNote());
      if (serialized !== currentScratchpad) {
        untracked(() => this.sessionService.setScratchpadNote(serialized));
      }
    });

    // 4b. Derive inline milestone context from TaskResponse, or fetch roadmap detail if absent
    effect(() => {
      const task = this.sessionService.activeFocusTask();
      const active = this.sessionService.activeSession();
      if (!task?.roadmap_id || !task?.milestone_id) {
        untracked(() => this.sessionService.milestoneContext.set(null));
        return;
      }
      if (untracked(() => this.sessionService.applyInlineMilestoneContext(task))) {
        return;
      }
      if (active?.status === 'IN_PROGRESS') {
        untracked(() =>
          this.sessionService.loadMilestoneContext(task.roadmap_id, task.milestone_id)
        );
      } else {
        untracked(() => this.sessionService.milestoneContext.set(null));
      }
    });

    // 5. Focus Shield & Global Keyboard Listeners
    const onVisibilityChange = (): void => {
      if (
        typeof document !== 'undefined' &&
        document.hidden &&
        this.sessionService.isRunning() &&
        this.studioStore.shieldConfig().tabGuardEnabled
      ) {
        this.studioStore.recordDistraction();
      }
    };

    const onBeforeUnload = (event: BeforeUnloadEvent): void => {
      if (
        this.sessionService.isRunning() &&
        this.studioStore.shieldConfig().zenLockEnabled
      ) {
        event.preventDefault();
      }
    };

    const onFullscreenChange = (): void => {
      if (typeof document !== 'undefined') {
        this.studioStore.setFullscreen(Boolean(document.fullscreenElement));
      }
    };

    const onKeyDown = (event: KeyboardEvent): void => {
      const target = event.target as HTMLElement | null;
      const tagName = target?.tagName?.toUpperCase() ?? '';
      const isEditable =
        tagName === 'INPUT' ||
        tagName === 'TEXTAREA' ||
        tagName === 'SELECT' ||
        Boolean(target?.isContentEditable);

      if (isEditable) {
        return;
      }

      if (event.key === 'Escape') {
        if (this.finalizeModalOpen()) {
          return;
        } else if (this.studioStore.activeToolPopover() !== null) {
          this.studioStore.closeToolPopover();
        } else if (this.isMobileDialogViewport() && this.studioStore.notesPanelOpen()) {
          this.studioStore.setNotesPanelOpen(false);
        } else if (this.mobileLeftOpen()) {
          this.mobileLeftOpen.set(false);
        } else if (this.studioStore.focusMode()) {
          this.studioStore.setFocusMode(false);
        }
        return;
      }

      if (
        (event.key === 'n' || event.key === 'N') &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.altKey
      ) {
        this.studioStore.toggleNotesPanel();
      }
    };

    const onResize = (): void => {
      if (typeof window !== 'undefined') {
        const mobile = window.innerWidth < 1024;
        this.isMobileDialogViewport.set(mobile);
        if (!mobile && this.mobileLeftOpen()) {
          this.mobileLeftOpen.set(false);
        }
      }
    };

    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', onVisibilityChange);
      document.addEventListener('fullscreenchange', onFullscreenChange);
      document.addEventListener('keydown', onKeyDown);
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('beforeunload', onBeforeUnload);
      window.addEventListener('resize', onResize);
    }

    this.destroyRef.onDestroy(() => {
      this.titleService.setTitle(this.originalTitle);
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', onVisibilityChange);
        document.removeEventListener('fullscreenchange', onFullscreenChange);
        document.removeEventListener('keydown', onKeyDown);
      }
      if (typeof window !== 'undefined') {
        window.removeEventListener('beforeunload', onBeforeUnload);
        window.removeEventListener('resize', onResize);
      }
    });
  }

  hasPendingChanges(): boolean {
    return this.sessionService.isRunning();
  }

  getPendingChangesMessage(): string {
    return 'Phiên học Pomodoro vẫn đang chạy. Bạn có chắc muốn rời khỏi Không gian học tập?';
  }

  ngOnInit(): void {
    this.studioStore.syncFromServer();
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const taskId = params.get('taskId');
      this.preferredTaskId.set(taskId);
      this.loadInitialWorkspace(taskId);
    });
  }

  refreshWorkspace(): void {
    this.loadInitialWorkspace(this.preferredTaskId());
  }

  selectMode(mode: SessionMode): void {
    if (mode === 'MVS') {
      this.activeTabMode.set('mvs');
      this.plannedMinutes.set(15);
    } else {
      this.activeTabMode.set('pomodoro');
      this.plannedMinutes.set(this.studioStore.defaultPomodoroMinutes() || 25);
    }
  }

  selectTabMode(tab: TimerTabMode): void {
    this.activeTabMode.set(tab);
    if (tab === 'mvs') {
      this.plannedMinutes.set(15);
    } else if (tab === 'pomodoro') {
      this.plannedMinutes.set(this.studioStore.defaultPomodoroMinutes() || 25);
    }
  }

  onPlannedMinutesChange(val: number | string): void {
    const parsed = Number(val);
    if (!Number.isNaN(parsed)) {
      this.plannedMinutes.set(Math.min(180, Math.max(5, Math.round(parsed))));
    }
  }

  toggleTaskSelection(taskId: string): void {
    this.selectedTaskIds.update((current) =>
      current.includes(taskId) ? current.filter((id) => id !== taskId) : [...current, taskId]
    );
  }

  startStudySession(): void {
    const ids = this.selectedTaskIds();
    if (ids.length === 0) return;

    const tab = this.activeTabMode();
    const sessionMode: SessionMode = tab === 'mvs' ? 'MVS' : 'STANDARD';
    this.sessionService.mode.set(tab === 'stopwatch' ? 'stopwatch' : 'pomodoro');
    this.studioStore.resetSessionDistractions();

    const serializedNotes = this.studioStore.serializeNotesForScratchpad();

    this.sessionService
      .beginSession({
        task_ids: ids,
        session_mode: sessionMode,
        planned_minutes: this.plannedMinutes(),
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          if (serializedNotes.length > 0) {
            this.sessionService.setScratchpadNote(serializedNotes);
          }
          this.appToast.success(
            'Phiên học đã bắt đầu',
            'Chúc bạn tập trung hiệu quả.'
          );
        },
        error: () => {
          if (this.sessionService.errorState()?.code === 'ACTIVE_SESSION_EXISTS') {
            this.refreshWorkspace();
          }
        },
      });
  }

  openFinalizeModal(earlyStop: boolean): void {
    this.sessionService.clearError();
    this.isEarlyStop.set(earlyStop);
    this.finalizeModalOpen.set(true);
    this.sessionService.setFinalizing(true);
  }

  closeFinalizeModal(): void {
    this.finalizeModalOpen.set(false);
    this.sessionService.setFinalizing(false);
    this.sessionService.clearError();
  }

  onExitSession(): void {
    this.closeFinalizeModal();
    this.switchTaskWarning.set(null);
    this.sessionService.exitSession();
    this.appToast.info(
      'Đã thoát phiên học',
      'Phiên chưa kết thúc. Quay lại trong 5 phút để học tiếp.'
    );
    void this.router.navigate(['/dashboard']);
  }

  onSubmitFinalize(request: FinalizeSessionRequest): void {
    this.sessionService
      .finalizeSession({
        ...request,
        scratchpad_content: this.sessionService.scratchpadNote(),
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.closeFinalizeModal();
          this.switchTaskWarning.set(null);
          this.appToast.success(
            'Đã hoàn tất phiên học',
            'Tiến độ và ghi chú rút ra của bạn đã được lưu.'
          );
          this.refreshWorkspace();
        },
      });
  }

  onAttemptSwitchOutsideTask(_task: TaskResponse): void {
    this.switchTaskWarning.set(
      'Cần hoàn tất hoặc dừng sớm phiên hiện tại trước khi chuyển sang nhiệm vụ khác'
    );
  }

  dismissSwitchTaskWarning(): void {
    this.switchTaskWarning.set(null);
  }

  onEndSessionFromWarning(): void {
    this.switchTaskWarning.set(null);
    this.openFinalizeModal(true);
  }

  onPinNewNote(payload: { title: string; content: string; color: StickyNoteColor }): void {
    this.studioStore.pinNewNoteFromComposer(
      payload.content,
      payload.color,
      this.sessionService.sessionId(),
      this.sessionService.activeFocusTaskId(),
      payload.title
    );
  }

  onToggleTaskComplete(task: TaskResponse): void {
    this.togglingTaskId.set(task.id);
    this.sessionService
      .toggleTaskCompletion(task)
      .pipe(
        finalize(() => this.togglingTaskId.set(null)),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe();
  }

  onResolveDebt(payload: { sessionId: string; takeaway: string; selfConfidence: number }): void {
    this.sessionService
      .resolvePendingTakeaway(payload.sessionId, {
        takeaway: payload.takeaway,
        self_confidence: payload.selfConfidence,
      })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.appToast.success(
            'Đã kết thúc phiên trước',
            'Ghi chú và lịch sử phiên học đã được lưu.'
          );
          this.refreshWorkspace();
        },
      });
  }

  onStartBreak(payload: { type: BreakType; minutes: number }): void {
    this.sessionService.startBreak(payload.type, payload.minutes);
  }

  openLeftPanel(): void {
    this.studioStore.setLeftPanelCollapsed(false);
    if (typeof window !== 'undefined') {
      const mobile = window.innerWidth < 1024;
      this.isMobileDialogViewport.set(mobile);
      if (mobile) {
        this.mobileLeftOpen.set(true);
      }
    }
  }

  focusTaskPanel(): void {
    this.openLeftPanel();
    afterNextRender(() => this.taskPanel()?.nativeElement.focus(), { injector: this.injector });
  }

  onMobileToggleNotes(): void {
    if (typeof window !== 'undefined') {
      this.isMobileDialogViewport.set(window.innerWidth < 1024);
    }
    this.studioStore.toggleNotesPanel();
  }

  onToggleNotesFromLeftPanel(): void {
    if (this.isMobileDialogViewport() && this.mobileLeftOpen()) {
      this.mobileLeftOpen.set(false);
    }
    this.studioStore.toggleNotesPanel();
  }

  onLeftWrapperClick(event: MouseEvent): void {
    if (
      this.isMobileDialogViewport() &&
      this.mobileLeftOpen() &&
      event.target === event.currentTarget
    ) {
      this.mobileLeftOpen.set(false);
    }
  }

  onNotesWrapperClick(event: MouseEvent): void {
    if (
      this.isMobileDialogViewport() &&
      this.studioStore.notesPanelOpen() &&
      event.target === event.currentTarget
    ) {
      this.studioStore.setNotesPanelOpen(false);
    }
  }

  onLeftPanelCollapse(): void {
    if (this.mobileLeftOpen()) {
      this.mobileLeftOpen.set(false);
    } else {
      this.studioStore.setLeftPanelCollapsed(true);
    }
  }

  toggleFullscreen(): void {
    if (typeof document === 'undefined') return;
    if (document.fullscreenElement) {
      void document.exitFullscreen?.();
    } else {
      void document.documentElement.requestFullscreen?.();
    }
  }

  protected mobileLeftModalCardClass(): string {
    const surface = this.isDarkScene()
      ? 'border-white/15 bg-slate-950/90'
      : 'border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]';
    return `w-full max-w-[min(94vw,440px)] max-h-[85vh] overflow-y-auto rounded-2xl border ${surface} p-3 shadow-2xl lg:w-full lg:max-w-none lg:max-h-none lg:overflow-visible lg:rounded-none lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none`;
  }

  protected mobileNotesModalCardClass(): string {
    return 'w-full max-w-[min(94vw,440px)] max-h-[85vh] overflow-y-auto rounded-2xl shadow-2xl lg:w-full lg:max-w-none lg:max-h-none lg:overflow-visible lg:rounded-none lg:shadow-none';
  }

  protected studioBarBtnClass(active: boolean): string {
    return active
      ? 'border-[var(--ws-accent,var(--primary))] bg-[var(--ws-surface-elevated,var(--surface-container-low))] text-[var(--ws-accent,var(--primary))]'
      : 'border-[var(--ws-border,var(--outline-variant))] bg-[var(--ws-surface-control,var(--surface))] text-[var(--ws-text-primary,var(--on-surface))] hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))]';
  }

  private loadInitialWorkspace(taskId: string | null): void {
    this.sessionService
      .loadWorkspace(taskId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((focus) => {
        const active = this.sessionService.activeSession();
        if (active) {
          this.activeTabMode.set(active.session_mode === 'MVS' ? 'mvs' : 'pomodoro');
          this.sessionService.mode.set('pomodoro');
        }

        const available = this.sessionService.availableTasks();
        if (taskId && available.some((t) => t.id === taskId)) {
          this.selectedTaskIds.set([taskId]);
          const matched = available.find((t) => t.id === taskId);
          if (matched && this.activeTabMode() === 'pomodoro') {
            this.plannedMinutes.set(Math.min(180, Math.max(15, matched.estimated_minutes || 25)));
          }
        } else if (focus?.focus_task) {
          this.selectedTaskIds.set([focus.focus_task.id]);
          if (this.activeTabMode() === 'pomodoro') {
            this.plannedMinutes.set(
              Math.min(180, Math.max(15, focus.focus_task.estimated_minutes || 25))
            );
          }
        } else if (available.length > 0 && this.selectedTaskIds().length === 0) {
          this.selectedTaskIds.set([available[0].id]);
        }
      });
  }
}
