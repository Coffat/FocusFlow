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
import { HasPendingChanges } from '../../core/guards/pending-changes.guard';
import { AppToastService } from '../../core/services/app-toast.service';
import { WorkspaceSessionService } from '../../core/services/workspace-session.service';
import { ButtonDirective } from '../../shared/ui/button/button.directive';
import { ErrorStateComponent } from '../../shared/ui/error-state/error-state.component';
import { AmbientAudioService } from './data/ambient-audio.service';
import { WorkspaceStudioStore } from './data/workspace-studio.store';
import {
  BreakType,
  FinalizeSessionRequest,
  SessionMode,
  StickyNoteColor,
  TaskResponse,
  TimerTabMode,
} from './models/workspace.model';
import { WorkspaceClockModesComponent } from './ui/workspace-clock-modes.component';
import { WorkspaceClockComponent } from './ui/workspace-clock.component';
import { WorkspaceFinalizeModalComponent } from './ui/workspace-finalize-modal.component';
import { WorkspaceLeftPanelComponent } from './ui/workspace-left-panel.component';
import { WorkspaceSceneBackdropComponent } from './ui/workspace-scene-backdrop.component';
import { WorkspaceStickyNoteCardComponent } from './ui/workspace-sticky-note-card.component';
import { WorkspaceStickyNotesPanelComponent } from './ui/workspace-sticky-notes-panel.component';
import { WorkspaceToolPanelComponent } from './ui/workspace-tool-panel.component';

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
  template: `
    <div
      class="workspace-studio relative min-h-dvh w-full overflow-x-clip flex flex-col justify-center transition-colors duration-300"
      [attr.data-ws-contrast]="studioStore.isDarkSurface() ? 'dark' : 'light'"
      [class.text-white]="isDarkScene()"
    >
      <ff-workspace-scene-backdrop
        [scene]="studioStore.scene()"
        [zenDimmed]="studioStore.shieldConfig().zenLockEnabled && sessionService.isRunning()"
      />

      <ng-template #overdueLink>
        @if ((sessionService.todayFocus()?.overdue_tasks_count ?? 0) > 0) {
          <a
            routerLink="/tasks"
            data-testid="workspace-overdue-link"
            class="inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-lg px-2 text-xs font-medium text-[var(--ws-warning,var(--warning))] no-underline hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] sm:px-3"
          >
            <lucide-icon name="alert-triangle" [size]="14" aria-hidden="true" />
            <span>{{ sessionService.todayFocus()?.overdue_tasks_count }} việc quá hạn</span>
          </a>
        }
      </ng-template>

      @if (!studioStore.focusMode()) {
        <div
          class="relative z-20 mx-auto flex w-full max-w-[1520px] flex-wrap items-center justify-between gap-2 px-3 pt-4 sm:px-6 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)_minmax(0,1fr)]"
          role="group"
          aria-label="Điều hướng phiên học"
        >
          <div class="flex min-w-0 flex-wrap items-center gap-2">
            <a
              routerLink="/dashboard"
              data-testid="workspace-back-dashboard-btn"
              aria-label="Quay lại Tổng quan"
              class="hidden min-h-8 items-center gap-1.5 rounded-full border px-3 text-xs font-medium no-underline transition-colors backdrop-blur-sm focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] lg:inline-flex"
              [class]="studioBarBtnClass(false)"
            >
              <lucide-icon name="arrow-left" [size]="14" aria-hidden="true" />
              Tổng quan
            </a>
            <a
              routerLink="/dashboard"
              data-testid="mobile-back-dashboard-btn"
              aria-label="Quay lại Tổng quan"
              class="grid size-9 place-items-center rounded-full border no-underline transition-colors backdrop-blur-sm focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] lg:hidden"
              [class]="studioBarBtnClass(false)"
            >
              <lucide-icon name="arrow-left" [size]="14" aria-hidden="true" />
            </a>
            @if (studioStore.leftPanelCollapsed()) {
              <button
                type="button"
                data-testid="open-left-panel-btn"
                (click)="openLeftPanel()"
                class="hidden min-h-9 items-center gap-2 rounded-lg border px-3 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] lg:inline-flex"
                [class]="studioBarBtnClass(false)"
              >
                <lucide-icon name="panel-left-open" [size]="14" aria-hidden="true" />
                Mở bảng điều khiển
              </button>
            }
            <button
              type="button"
              data-testid="mobile-open-left-panel-btn"
              (click)="openLeftPanel()"
              aria-label="Mở bảng nhiệm vụ"
              class="inline-flex min-h-9 items-center gap-2 rounded-lg border px-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] lg:hidden"
              [class]="studioBarBtnClass(mobileLeftOpen())"
            >
              <lucide-icon name="panel-left-open" [size]="14" aria-hidden="true" />
              Nhiệm vụ
            </button>
          </div>

          @if (!isMobileDialogViewport() && !isInitialLoading()) {
            <ff-workspace-clock-modes
              class="col-start-2"
              [activeTabMode]="activeTabMode()"
              [activeSession]="sessionService.activeSession()"
              (selectTabMode)="selectTabMode($event)"
            />
          }

          <div class="ml-auto flex flex-wrap items-center gap-2 lg:col-start-3 lg:justify-end">
            <ng-container [ngTemplateOutlet]="overdueLink" />
            <button
              type="button"
              data-testid="mobile-open-notes-btn"
              (click)="onMobileToggleNotes()"
              aria-label="Mở ghi chú"
              [attr.aria-pressed]="studioStore.notesPanelOpen()"
              class="inline-flex min-h-9 min-w-9 items-center justify-center gap-2 rounded-lg border px-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] lg:hidden"
              [class]="studioBarBtnClass(studioStore.notesPanelOpen())"
            >
              <lucide-icon name="sticky-note" [size]="14" aria-hidden="true" />
              <span class="hidden sm:inline">Ghi chú</span>
              @if (studioStore.notes().length > 0) {
                <span class="hidden tabular-nums sm:inline">{{ studioStore.notes().length }}</span>
              }
            </button>
          </div>
        </div>
      }

      <ng-template #workspaceNotices>
        @if (
          sessionService.errorState() ||
          sessionService.lastFinalizedSession() ||
          studioStore.showReturnBanner() ||
          switchTaskWarning()
        ) {
          <div class="workspace-notices relative z-20 mx-auto mt-3 flex w-full max-w-xl flex-col gap-2 px-3">
            <!-- Global Error Banner -->
            @if (sessionService.errorState(); as err) {
              <ff-error-state
                data-testid="workspace-error-banner"
                [title]="
                  err.isOffline
                    ? 'Mất kết nối mạng'
                    : err.isTimeout
                      ? 'Yêu cầu quá thời gian chờ'
                      : 'Không thể thực hiện thao tác'
                "
                [message]="err.message"
                [code]="err.code"
                [correlationId]="err.correlationId"
                retryLabel="Thử lại"
                [showRetry]="true"
                [dismissible]="true"
                [compact]="true"
                (retry)="refreshWorkspace()"
                (dismiss)="sessionService.clearError()"
              />
            }

            <!-- Session Finalized Success Banner -->
            @if (sessionService.lastFinalizedSession(); as finished) {
              <div
                role="status"
                data-testid="session-finalized-banner"
                class="workspace-notice workspace-notice--success flex shrink-0 flex-col gap-2.5 rounded-xl border p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div class="flex min-w-0 items-start gap-2.5">
                  <lucide-icon name="check-circle-2" [size]="18" class="mt-0.5 shrink-0 text-[var(--ws-notice-accent)]" aria-hidden="true" />
                  <div class="min-w-0 space-y-0.5">
                    <p class="m-0 text-sm font-semibold text-[var(--ws-notice-accent)]">Đã hoàn tất phiên học ({{ finished.actual_minutes }} phút)</p>
                    @if (finished.takeaway_content) {
                      <p class="m-0 truncate text-xs">
                        Đúc kết: “{{ finished.takeaway_content }}”
                      </p>
                    }
                  </div>
                </div>
                <div class="flex shrink-0 flex-wrap items-center justify-end gap-2">
                  <a routerLink="/analytics" appButton size="sm" class="min-h-11 sm:min-h-9">
                    Xem phân tích
                  </a>
                  <button type="button" appButton variant="ghost" size="sm" class="min-h-11 sm:min-h-9" (click)="sessionService.clearFinalizedBanner()">
                    Đóng
                  </button>
                </div>
              </div>
            }

            <!-- Focus Shield Return Banner -->
            @if (studioStore.showReturnBanner()) {
              <div
                role="status"
                data-testid="focus-return-banner"
                class="workspace-notice workspace-notice--warning flex shrink-0 flex-col gap-2.5 rounded-xl border p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div class="flex min-w-0 items-center gap-2.5">
                  <lucide-icon name="shield-alert" [size]="18" class="shrink-0 text-[var(--ws-notice-accent)]" aria-hidden="true" />
                  <div class="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
                    <p class="m-0 text-sm font-semibold text-[var(--ws-notice-accent)]">Bạn vừa rời tab học</p>
                    <p class="m-0 rounded-full bg-[var(--muted)] px-2 py-0.5 text-xs font-medium tabular-nums">
                      {{ studioStore.distractionCount() }} lần sao nhãng
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  appButton
                  size="sm"
                  class="min-h-11 shrink-0 self-end sm:min-h-9 sm:self-auto"
                  data-testid="dismiss-return-banner-btn"
                  (click)="studioStore.dismissReturnBanner()"
                >
                  Đã quay lại
                </button>
              </div>
            }

            <!-- Switch Outside Task Warning Banner -->
            @if (switchTaskWarning(); as warningMsg) {
              <div
                role="status"
                data-testid="switch-task-warning-banner"
                class="workspace-notice workspace-notice--warning flex shrink-0 flex-col gap-2.5 rounded-xl border p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div class="flex min-w-0 items-start gap-2.5 sm:items-center">
                  <lucide-icon name="alert-triangle" [size]="18" class="mt-0.5 shrink-0 text-[var(--ws-notice-accent)] sm:mt-0" aria-hidden="true" />
                  <p class="m-0 min-w-0 text-xs font-medium sm:text-sm">{{ warningMsg }}</p>
                </div>
                <div class="flex shrink-0 flex-wrap items-center justify-end gap-2">
                  <button
                    type="button"
                    appButton
                    size="sm"
                    class="min-h-11 sm:min-h-9"
                    data-testid="switch-task-end-session-btn"
                    (click)="onEndSessionFromWarning()"
                  >
                    Kết thúc phiên
                  </button>
                  <button
                    type="button"
                    appButton
                    variant="ghost"
                    size="sm"
                    class="min-h-11 sm:min-h-9"
                    data-testid="dismiss-switch-task-warning-btn"
                    (click)="dismissSwitchTaskWarning()"
                  >
                    Đóng
                  </button>
                </div>
              </div>
            }
          </div>
        }
      </ng-template>

      @if (isInitialLoading() || studioStore.focusMode() || studioStore.leftPanelCollapsed()) {
        <ng-container [ngTemplateOutlet]="workspaceNotices" />
      }

      <!-- Loading State -->
      @if (isInitialLoading()) {
        <div class="relative z-10 w-full max-w-md mx-auto px-4 py-8">
          <div class="p-8 rounded-2xl border border-[var(--border)] bg-[var(--card)] text-[var(--foreground)] flex flex-col items-center justify-center gap-3 text-center">
            <lucide-icon name="refresh-cw" [size]="24" class="animate-spin text-[var(--primary)]" aria-hidden="true"></lucide-icon>
            <p class="text-sm text-[var(--muted-foreground)] m-0">Đang đồng bộ phiên học và hàng đợi hôm nay...</p>
          </div>
        </div>
      } @else if (studioStore.focusMode()) {
        <!-- Focus Mode: ONLY Ring Timer + Active Task Context + Exit Button -->
        <section
          data-testid="workspace-focus-mode-region"
          class="workspace-clock-stage relative z-10 flex-1 flex items-center justify-center px-4 py-5"
        >
          <div class="workspace-clock-frame w-full max-w-2xl">
            <ff-workspace-clock
              [activeTabMode]="activeTabMode()"
              [clockStyle]="studioStore.clockStyle()"
              [clockSize]="studioStore.clockSize()"
              [showSeconds]="studioStore.showSeconds()"
              [activeSession]="sessionService.activeSession()"
              [isRunning]="sessionService.isRunning()"
              [isSubmitting]="sessionService.isSubmitting()"
              [plannedMinutes]="plannedMinutes()"
              [elapsedSeconds]="sessionService.elapsedSeconds()"
              [remainingSeconds]="sessionService.remainingSeconds()"
              [progressPercentage]="sessionService.progressPercentage()"
              [heartbeatStatus]="sessionService.heartbeatStatus()"
              [activeBreakType]="sessionService.activeBreakType()"
              [breakDurationMinutes]="sessionService.breakDurationMinutes()"
              [breakRemainingSeconds]="sessionService.breakRemainingSeconds()"
              [isBreakRunning]="sessionService.isBreakRunning()"
              [breakProgressPercentage]="sessionService.breakProgressPercentage()"
              [canStartSession]="canStartSession()"
              [selectedTaskCount]="selectedTaskIds().length"
              [focusScore]="studioStore.focusScore()"
              [activeTask]="activeTask()"
              [milestoneContext]="milestoneContext()"
              [completedPomodorosToday]="sessionService.completedPomodorosToday()"
              [focusMode]="true"
              (selectTabMode)="selectTabMode($event)"
              (selectDuration)="onPlannedMinutesChange($event)"
              (startSession)="startStudySession()"
              (chooseTask)="focusTaskPanel()"
              (pauseSession)="sessionService.pauseSession()"
              (resumeSession)="sessionService.resumeSession()"
              (openFinalize)="openFinalizeModal($event)"
              (startBreak)="onStartBreak($event)"
              (pauseBreak)="sessionService.pauseBreak()"
              (resumeBreak)="sessionService.resumeBreak()"
              (stopBreak)="sessionService.stopBreak()"
              (exitFocusMode)="studioStore.setFocusMode(false)"
            />
          </div>
        </section>
      } @else if (studioStore.leftPanelCollapsed()) {
        <!-- Collapsed Layout: Centered Clock + Optional Right Notes Region -->
        <section class="workspace-clock-stage relative z-10 flex-1 flex items-center justify-center px-4 py-5">
          <div class="workspace-clock-frame w-full max-w-2xl">
            <ff-workspace-clock
              [showModePicker]="isMobileDialogViewport()"
              [activeTabMode]="activeTabMode()"
              [clockStyle]="studioStore.clockStyle()"
              [clockSize]="studioStore.clockSize()"
              [showSeconds]="studioStore.showSeconds()"
              [activeSession]="sessionService.activeSession()"
              [isRunning]="sessionService.isRunning()"
              [isSubmitting]="sessionService.isSubmitting()"
              [plannedMinutes]="plannedMinutes()"
              [elapsedSeconds]="sessionService.elapsedSeconds()"
              [remainingSeconds]="sessionService.remainingSeconds()"
              [progressPercentage]="sessionService.progressPercentage()"
              [heartbeatStatus]="sessionService.heartbeatStatus()"
              [activeBreakType]="sessionService.activeBreakType()"
              [breakDurationMinutes]="sessionService.breakDurationMinutes()"
              [breakRemainingSeconds]="sessionService.breakRemainingSeconds()"
              [isBreakRunning]="sessionService.isBreakRunning()"
              [breakProgressPercentage]="sessionService.breakProgressPercentage()"
              [canStartSession]="canStartSession()"
              [selectedTaskCount]="selectedTaskIds().length"
              [focusScore]="studioStore.focusScore()"
              [activeTask]="activeTask()"
              [milestoneContext]="milestoneContext()"
              [completedPomodorosToday]="sessionService.completedPomodorosToday()"
              [focusMode]="false"
              (selectTabMode)="selectTabMode($event)"
              (selectDuration)="onPlannedMinutesChange($event)"
              (startSession)="startStudySession()"
              (chooseTask)="focusTaskPanel()"
              (pauseSession)="sessionService.pauseSession()"
              (resumeSession)="sessionService.resumeSession()"
              (openFinalize)="openFinalizeModal($event)"
              (startBreak)="onStartBreak($event)"
              (pauseBreak)="sessionService.pauseBreak()"
              (resumeBreak)="sessionService.resumeBreak()"
              (stopBreak)="sessionService.stopBreak()"
              (exitFocusMode)="studioStore.setFocusMode(false)"
            />
          </div>
        </section>

        @if (showNotesRegion()) {
          @if (studioStore.notesPanelOpen()) {
            <div
              class="fixed inset-0 z-30 bg-black/45 backdrop-blur-[2px] lg:hidden"
              (click)="studioStore.setNotesPanelOpen(false)"
              aria-hidden="true"
            ></div>
          }
          <div
            class="workspace-scroll-panel workspace-floating-notes"
            data-testid="workspace-notes-region"
            [attr.role]="isMobileDialogViewport() && studioStore.notesPanelOpen() ? 'dialog' : null"
            [attr.aria-modal]="isMobileDialogViewport() && studioStore.notesPanelOpen() ? 'true' : null"
            [attr.aria-label]="isMobileDialogViewport() && studioStore.notesPanelOpen() ? 'Ghi chú phiên học' : null"
            (click)="onNotesWrapperClick($event)"
            [class]="
              studioStore.notesPanelOpen()
                ? 'fixed inset-0 z-40 flex items-center justify-center p-3 lg:fixed lg:top-16 lg:right-6 lg:bottom-auto lg:left-auto lg:z-30 lg:block lg:w-[320px] lg:p-0'
                : 'hidden lg:block lg:fixed lg:top-16 lg:right-6 lg:z-20 lg:w-[320px]'
            "
          >
            <div
              [class]="
                studioStore.notesPanelOpen()
                  ? mobileNotesModalCardClass()
                  : ''
              "
            >
              <ff-workspace-sticky-notes-panel
                [composerOpen]="studioStore.notesPanelOpen()"
                [visiblePinnedNotes]="studioStore.visiblePinnedNotes()"
                [collectionNotes]="studioStore.collectionNotes()"
                [hasActiveSession]="sessionService.activeSession() !== null"
                [heartbeatStatus]="sessionService.heartbeatStatus()"
                [serializedLength]="studioStore.serializedNotesLength()"
                [isOverLimit]="studioStore.isScratchpadOverLimit()"
                [undoNotice]="studioStore.undoNotice()"
                (closeComposer)="studioStore.setNotesPanelOpen(false)"
                (pinNewNote)="onPinNewNote($event)"
                (updateNote)="studioStore.updateNote($event.id, { title: $event.title, content: $event.content })"
                (unpinNote)="studioStore.unpinNote($event)"
                (pinNote)="studioStore.togglePin($event)"
                (changeColor)="studioStore.updateNote($event.id, { color: $event.color })"
                (deleteNote)="studioStore.deleteNote($event)"
                (copyToTakeaway)="openFinalizeModal(false)"
                (undoAction)="studioStore.undoLastNoteAction()"
              />
            </div>
          </div>
        }
      } @else {
        <div
          class="workspace-grid relative z-10 mx-auto grid w-full max-w-[1520px] flex-1 grid-cols-1 items-start gap-5 px-3 py-5 sm:px-6 lg:grid-cols-[288px_minmax(0,1fr)_288px] lg:gap-6"
          [class.z-30]="isMobileDialogViewport() && (mobileLeftOpen() || studioStore.notesPanelOpen())"
        >
          <!-- Left Column: Consolidated Left Panel + Inline Tool Panel -->
          @if (mobileLeftOpen()) {
            <div
              class="fixed inset-0 z-30 bg-black/45 backdrop-blur-[2px] lg:hidden"
              (click)="mobileLeftOpen.set(false)"
              aria-hidden="true"
            ></div>
          }
          <div
            #taskPanel
            class="workspace-scroll-panel"
            data-testid="workspace-left-region"
            tabindex="-1"
            [attr.role]="isMobileDialogViewport() && mobileLeftOpen() ? 'dialog' : null"
            [attr.aria-modal]="isMobileDialogViewport() && mobileLeftOpen() ? 'true' : null"
            [attr.aria-label]="isMobileDialogViewport() && mobileLeftOpen() ? 'Bảng nhiệm vụ' : null"
            (click)="onLeftWrapperClick($event)"
            [class]="
              mobileLeftOpen()
                ? 'fixed inset-0 z-40 flex items-center justify-center p-3 lg:static lg:inset-auto lg:z-auto lg:block lg:p-0 lg:self-start'
                : 'hidden lg:block lg:self-start'
            "
          >
            <div
              [class]="
                mobileLeftOpen()
                  ? mobileLeftModalCardClass()
                  : ''
              "
            >
              <ff-workspace-left-panel
                [progress]="sessionService.todayProgress()"
                [completedPomodorosToday]="sessionService.completedPomodorosToday()"
                [localDate]="sessionService.todayFocus()?.local_date ?? ''"
                [tasks]="sessionService.availableTasks()"
                [activeSession]="sessionService.activeSession()"
                [activeSessionTasks]="sessionService.activeSessionTasks()"
                [pendingTakeawaySession]="sessionService.pendingTakeawaySession()"
                [selectedTaskIds]="selectedTaskIds()"
                [isSubmitting]="sessionService.isSubmitting()"
                [togglingTaskId]="togglingTaskId()"
                [isLoading]="sessionService.isLoading()"
                [isFullscreen]="studioStore.isFullscreen()"
                [focusMode]="studioStore.focusMode()"
                [activeFocusTaskId]="sessionService.activeFocusTaskId()"
                [activeTool]="studioStore.activeToolPopover()"
                [isAnySoundPlaying]="audioService.isAnySoundPlaying()"
                [isMuted]="audioService.isMuted()"
                [tabGuardEnabled]="studioStore.shieldConfig().tabGuardEnabled"
                [focusScore]="studioStore.focusScore()"
                [notesPanelOpen]="studioStore.notesPanelOpen()"
                [notesCount]="studioStore.notes().length"
                (toggleSelectTask)="toggleTaskSelection($event)"
                (toggleTaskComplete)="onToggleTaskComplete($event)"
                (resolveDebt)="onResolveDebt($event)"
                (collapsePanel)="onLeftPanelCollapse()"
                (refreshWorkspace)="refreshWorkspace()"
                (toggleFullscreen)="toggleFullscreen()"
                (toggleFocusMode)="studioStore.toggleFocusMode()"
                (selectFocusTask)="sessionService.setActiveFocusTask($event)"
                (attemptSwitchOutsideTask)="onAttemptSwitchOutsideTask($event)"
                (toggleTool)="studioStore.toggleToolPopover($event)"
                (toggleNotesPanel)="onToggleNotesFromLeftPanel()"
              >
                <ff-workspace-tool-panel
                  left-tool-panel
                  [activeTool]="studioStore.activeToolPopover()"
                  [scene]="studioStore.scene()"
                  [clockStyle]="studioStore.clockStyle()"
                  [clockSize]="studioStore.clockSize()"
                  [showSeconds]="studioStore.showSeconds()"
                  [showInTabTitle]="studioStore.showInTabTitle()"
                  [masterVolume]="audioService.masterVolume()"
                  [isMuted]="audioService.isMuted()"
                  [chimeEnabled]="audioService.chimeEnabled()"
                  [channels]="audioService.channels()"
                  [embedProvider]="audioService.embedProvider()"
                  [safeEmbedUrl]="audioService.safeEmbedResourceUrl()"
                  [embedRawInput]="audioService.embedRawInput()"
                  [embedError]="audioService.embedError()"
                  [shieldConfig]="studioStore.shieldConfig()"
                  [distractionCount]="studioStore.distractionCount()"
                  [focusScore]="studioStore.focusScore()"
                  [isFullscreen]="studioStore.isFullscreen()"
                  (closePanel)="studioStore.closeToolPopover()"
                  (selectScene)="studioStore.setScene($event)"
                  (selectClockStyle)="studioStore.setClockStyle($event)"
                  (selectClockSize)="studioStore.setClockSize($event)"
                  (toggleShowSeconds)="studioStore.toggleShowSeconds()"
                  (toggleShowInTabTitle)="studioStore.toggleShowInTabTitle()"
                  (toggleChannel)="audioService.toggleChannel($event)"
                  (changeChannelVolume)="audioService.setChannelVolume($event.id, $event.volume)"
                  (changeMasterVolume)="audioService.setMasterVolume($event)"
                  (toggleMute)="audioService.toggleMute()"
                  (toggleChime)="audioService.toggleChime()"
                  (applySceneAudio)="audioService.applyScenePreset(studioStore.scene())"
                  (applyMediaEmbed)="audioService.setMediaEmbed($event)"
                  (clearMediaEmbed)="audioService.clearMediaEmbed()"
                  (toggleTabGuard)="studioStore.setTabGuardEnabled($event)"
                  (toggleZenLock)="studioStore.setZenLockEnabled($event)"
                  (toggleFullscreen)="toggleFullscreen()"
                  (addBlockedSite)="studioStore.addBlockedSite($event)"
                  (removeBlockedSite)="studioStore.removeBlockedSite($event)"
                  (addParkingThought)="studioStore.addThought($event)"
                  (toggleParkingThought)="studioStore.toggleThought($event)"
                  (removeParkingThought)="studioStore.removeThought($event)"
                />
              </ff-workspace-left-panel>
            </div>
          </div>

          <!-- Clock -->
          <section class="workspace-clock-stage flex min-w-0 flex-col items-center justify-center lg:col-start-2 lg:self-center">
            <ng-container [ngTemplateOutlet]="workspaceNotices" />
            <div class="workspace-clock-frame w-full max-w-2xl">
              <ff-workspace-clock
                [showModePicker]="isMobileDialogViewport()"
                [activeTabMode]="activeTabMode()"
                [clockStyle]="studioStore.clockStyle()"
                [clockSize]="studioStore.clockSize()"
                [showSeconds]="studioStore.showSeconds()"
                [activeSession]="sessionService.activeSession()"
                [isRunning]="sessionService.isRunning()"
                [isSubmitting]="sessionService.isSubmitting()"
                [plannedMinutes]="plannedMinutes()"
                [elapsedSeconds]="sessionService.elapsedSeconds()"
                [remainingSeconds]="sessionService.remainingSeconds()"
                [progressPercentage]="sessionService.progressPercentage()"
                [heartbeatStatus]="sessionService.heartbeatStatus()"
                [activeBreakType]="sessionService.activeBreakType()"
                [breakDurationMinutes]="sessionService.breakDurationMinutes()"
                [breakRemainingSeconds]="sessionService.breakRemainingSeconds()"
                [isBreakRunning]="sessionService.isBreakRunning()"
                [breakProgressPercentage]="sessionService.breakProgressPercentage()"
                [canStartSession]="canStartSession()"
                [selectedTaskCount]="selectedTaskIds().length"
                [focusScore]="studioStore.focusScore()"
                [activeTask]="activeTask()"
                [milestoneContext]="milestoneContext()"
                [completedPomodorosToday]="sessionService.completedPomodorosToday()"
                [focusMode]="false"
                (selectTabMode)="selectTabMode($event)"
                (selectDuration)="onPlannedMinutesChange($event)"
                (startSession)="startStudySession()"
                (chooseTask)="focusTaskPanel()"
                (pauseSession)="sessionService.pauseSession()"
                (resumeSession)="sessionService.resumeSession()"
                (openFinalize)="openFinalizeModal($event)"
                (startBreak)="onStartBreak($event)"
                (pauseBreak)="sessionService.pauseBreak()"
                (resumeBreak)="sessionService.resumeBreak()"
                (stopBreak)="sessionService.stopBreak()"
                (exitFocusMode)="studioStore.setFocusMode(false)"
              />
            </div>
          </section>

          <!-- Right column: Sticky notes -->
          @if (showNotesRegion()) {
            @if (studioStore.notesPanelOpen()) {
              <div
                class="fixed inset-0 z-30 bg-black/45 backdrop-blur-[2px] lg:hidden"
                (click)="studioStore.setNotesPanelOpen(false)"
                aria-hidden="true"
              ></div>
            }
            <div
              class="workspace-scroll-panel lg:col-start-3"
              data-testid="workspace-notes-region"
              [attr.role]="isMobileDialogViewport() && studioStore.notesPanelOpen() ? 'dialog' : null"
              [attr.aria-modal]="isMobileDialogViewport() && studioStore.notesPanelOpen() ? 'true' : null"
              [attr.aria-label]="isMobileDialogViewport() && studioStore.notesPanelOpen() ? 'Ghi chú phiên học' : null"
              (click)="onNotesWrapperClick($event)"
              [class]="
                studioStore.notesPanelOpen()
                  ? 'fixed inset-0 z-40 flex items-center justify-center p-3 lg:static lg:inset-auto lg:z-30 lg:block lg:min-w-0 lg:p-0 lg:self-start'
                  : 'hidden lg:block lg:min-w-0 lg:self-start'
              "
            >
              <div
                [class]="
                  studioStore.notesPanelOpen()
                    ? mobileNotesModalCardClass()
                    : ''
                "
              >
                <ff-workspace-sticky-notes-panel
                  [composerOpen]="studioStore.notesPanelOpen()"
                  [visiblePinnedNotes]="studioStore.visiblePinnedNotes()"
                  [collectionNotes]="studioStore.collectionNotes()"
                  [hasActiveSession]="sessionService.activeSession() !== null"
                  [heartbeatStatus]="sessionService.heartbeatStatus()"
                  [serializedLength]="studioStore.serializedNotesLength()"
                  [isOverLimit]="studioStore.isScratchpadOverLimit()"
                  [undoNotice]="studioStore.undoNotice()"
                  (closeComposer)="studioStore.setNotesPanelOpen(false)"
                  (pinNewNote)="onPinNewNote($event)"
                  (updateNote)="studioStore.updateNote($event.id, { title: $event.title, content: $event.content })"
                  (unpinNote)="studioStore.unpinNote($event)"
                  (pinNote)="studioStore.togglePin($event)"
                  (changeColor)="studioStore.updateNote($event.id, { color: $event.color })"
                  (deleteNote)="studioStore.deleteNote($event)"
                  (copyToTakeaway)="openFinalizeModal(false)"
                  (undoAction)="studioStore.undoLastNoteAction()"
                />
              </div>
            </div>
          }
        </div>
      }

      <!-- Desktop Floating Pinned Notes Overlay (>= lg) -->
      @if (!studioStore.focusMode() && studioStore.visiblePinnedNotes().length > 0) {
        <div
          data-testid="desktop-floating-notes-layer"
          aria-label="Ghi chú đã ghim trên Studio"
          class="hidden lg:block pointer-events-none absolute inset-0 z-20 overflow-hidden"
        >
          @for (note of studioStore.visiblePinnedNotes(); track note.id; let idx = $index) {
            <ff-workspace-sticky-note-card
              [note]="note"
              [index]="idx"
              [isEditing]="floatingEditingNoteId() === note.id"
              [hasActiveSession]="sessionService.activeSession() !== null"
              [draggableMode]="true"
              (unpin)="studioStore.unpinNote($event)"
              (updateNote)="studioStore.updateNote($event.id, { title: $event.title, content: $event.content })"
              (changeColor)="studioStore.updateNote($event.id, { color: $event.color })"
              (deleteNote)="studioStore.deleteNote($event)"
              (copyToTakeaway)="openFinalizeModal(false)"
              (startEdit)="floatingEditingNoteId.set($event)"
              (stopEdit)="floatingEditingNoteId.set(null)"
              (bringToFront)="studioStore.bringNoteToFront($event)"
              (moveNote)="studioStore.updateNotePosition($event.id, $event.posX, $event.posY)"
            />
          }
        </div>
      }

      <!-- Finalize / Early Stop Modal -->
      <ff-workspace-finalize-modal
        [isOpen]="finalizeModalOpen()"
        [earlyStop]="isEarlyStop()"
        [activeSessionTasks]="sessionService.activeSessionTasks()"
        [stickyNotes]="studioStore.sortedNotes()"
        [elapsedMinutes]="sessionService.elapsedMinutes()"
        [focusScore]="studioStore.focusScore()"
        [isSubmitting]="sessionService.isSubmitting()"
        [errorMessage]="finalizeErrorMessage()"
        (closeModal)="closeFinalizeModal()"
        (submitFinalize)="onSubmitFinalize($event)"
        (exitSession)="onExitSession()"
      />
    </div>
  `,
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
