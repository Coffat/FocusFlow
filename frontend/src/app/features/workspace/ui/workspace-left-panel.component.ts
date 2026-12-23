import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  output,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  EyeOff,
  Focus,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Maximize2,
  Minimize2,
  Palette,
  PanelLeftClose,
  RotateCw,
  Shield,
  StickyNote,
  Volume2,
  VolumeX,
  X,
} from 'lucide-angular';
import { evaluateTakeawayCheck } from '../../../core/services/workspace-session.service';
import { TaskResourceListComponent } from '../../../shared/components/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '../../../shared/components/task-resource-list/task-resource.utils';
import { BadgeDirective } from '../../../shared/ui/badge/badge.directive';
import { ButtonDirective } from '../../../shared/ui/button/button.directive';
import { EmptyStateComponent } from '../../../shared/ui/empty-state/empty-state.component';
import {
  StudySessionResponse,
  TaskFilterMode,
  TaskResponse,
  TodayProgressSummary,
  WorkspaceToolPopover,
} from '../models/workspace.model';

const TARGET_POMODOROS_PER_DAY = 4;

@Component({
  selector: 'ff-workspace-left-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RouterLink,
    LucideAngularModule,
    ButtonDirective,
    BadgeDirective,
    EmptyStateComponent,
    TaskResourceListComponent,
  ],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Check,
        CheckCircle2,
        Clock,
        EyeOff,
        Focus,
        Maximize2,
        Minimize2,
        Palette,
        PanelLeftClose,
        RotateCw,
        Shield,
        StickyNote,
        Volume2,
        VolumeX,
        X,
      }),
    },
  ],
  styles: [`
    .panel-card {
      border: 1px solid var(--ws-border, var(--outline-variant));
      background: var(--ws-surface-panel, var(--surface-container-lowest));
      color: var(--ws-text-primary, var(--on-surface));
      backdrop-filter: var(--ws-panel-blur, blur(16px));
    }

    .takeaway-card {
      border-color: color-mix(in srgb, var(--ws-warning, var(--warning)) 28%, var(--ws-border, var(--outline-variant)));
    }

    .panel-heading {
      font-family: var(--font-sans);
    }

    .takeaway-confidence[aria-pressed='true'] {
      background: color-mix(in srgb, var(--ws-accent, var(--primary)) 16%, var(--ws-surface-control, var(--surface)));
      color: var(--ws-accent, var(--primary));
    }

    .selected-task {
      border-color: color-mix(in srgb, var(--ws-accent, var(--primary)) 48%, var(--ws-border, var(--outline-variant)));
      background: color-mix(in srgb, var(--ws-accent, var(--primary)) 8%, transparent);
    }
  `],
  template: `
    <aside
      aria-label="Bảng tiến độ và nhiệm vụ hôm nay"
      class="flex h-full flex-col gap-3 font-sans"
    >
      <section
        aria-label="Phiên học hôm nay"
        class="panel-card rounded-xl p-3"
      >
        <header class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <h2
              class="m-0 text-base font-medium leading-tight"
            >
              Phiên học hôm nay
            </h2>
            @if (formattedLocalDate()) {
              <div
                class="mt-1 text-xs tabular-nums"
                style="color: var(--ws-text-secondary, var(--on-surface-variant));"
              >
                {{ formattedLocalDate() }}
              </div>
            }
          </div>

          <div class="flex shrink-0 items-center gap-0.5">
            <button
              type="button"
              appButton
              variant="ghost"
              size="icon"
              class="hidden lg:inline-flex h-7 w-7 rounded-md opacity-80 hover:opacity-100"
              aria-label="Thu gọn bảng điều khiển"
              title="Thu gọn"
              (click)="collapsePanel.emit()"
            >
              <lucide-icon name="panel-left-close" [size]="14" aria-hidden="true"></lucide-icon>
            </button>

            <button
              type="button"
              appButton
              variant="ghost"
              size="icon"
              class="inline-flex lg:hidden h-7 w-7 rounded-md opacity-80 hover:opacity-100"
              aria-label="Đóng bảng nhiệm vụ"
              title="Đóng"
              (click)="collapsePanel.emit()"
            >
              <lucide-icon name="x" [size]="14" aria-hidden="true"></lucide-icon>
            </button>
          </div>
        </header>

        <div class="mt-3 space-y-2">
          <div class="flex items-baseline justify-between gap-2">
            <p class="m-0 text-xs font-medium text-[var(--ws-text-secondary,var(--on-surface-variant))]">Tiến độ</p>
            <span
              class="shrink-0 text-xs font-semibold tabular-nums text-[var(--ws-accent,var(--primary))]"
            >
              {{ clampedPercentage() }}%
            </span>
          </div>

          <div
            role="progressbar"
            aria-label="Tỷ lệ hoàn thành nhiệm vụ hôm nay"
            [attr.aria-valuenow]="clampedPercentage()"
            aria-valuemin="0"
            aria-valuemax="100"
            class="h-1.5 w-full overflow-hidden rounded-full"
            style="background: var(--ws-border, var(--outline-variant));"
          >
            <div
              class="h-full rounded-full transition-[width] duration-300"
              [style.width.%]="clampedPercentage()"
              style="background: var(--ws-accent, #246B4A);"
            ></div>
          </div>

          <div
            class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 text-[11px] tabular-nums"
            style="color: var(--ws-text-secondary, var(--on-surface-variant));"
          >
            <span>{{ completedPomodorosToday() }} / {{ targetPomodoros }} phiên</span>
            <span>{{ progress().totalStudiedMinutes }} / {{ progress().totalPlannedMinutes }} phút</span>
          </div>
        </div>
      </section>

      @if (pendingTakeawaySession(); as debt) {
        <section
          aria-labelledby="left-panel-debt-heading"
          data-testid="pending-takeaway-card"
          class="panel-card takeaway-card grid gap-3 rounded-xl p-3"
        >
          <header class="flex items-center gap-2">
            <span class="grid size-8 shrink-0 place-items-center rounded-lg bg-[var(--ws-warning,var(--warning))]/10 text-[var(--ws-warning,var(--warning))]" aria-hidden="true">
              <lucide-icon name="alert-triangle" [size]="16" aria-hidden="true" />
            </span>
            <div class="min-w-0">
              <h3 id="left-panel-debt-heading" class="panel-heading m-0 text-sm font-semibold leading-tight">
                Phiên trước chưa kết thúc
              </h3>
              <p class="m-0 mt-0.5 text-[11px] tabular-nums text-[var(--ws-text-secondary,var(--on-surface-variant))]">
                {{ debtDate(debt.started_at) }} ·
                {{ debt.session_mode === 'MVS' ? 'Phiên ngắn' : 'Pomodoro' }} ·
                {{ debt.actual_minutes }} / {{ debt.planned_minutes }} phút
              </p>
            </div>
          </header>
          <p data-testid="pending-takeaway-reason" class="m-0 text-xs leading-relaxed">
            Bạn đã thoát khi chưa viết ghi chú nên phiên này chưa được tính. Viết ghi chú để kết thúc phiên,
            hoặc bắt đầu phiên mới để bỏ qua.
          </p>

          <div class="space-y-2">
            <label for="debt-takeaway-input" class="block text-xs font-medium">
              Ghi chú rút ra
            </label>
            <p id="debt-takeaway-rule" class="m-0 text-[11px] leading-relaxed text-[var(--ws-text-secondary,var(--on-surface-variant))]">
              Cần ít nhất 30 ký tự và 6 từ khác nhau.
            </p>
            <textarea
              id="debt-takeaway-input"
              data-testid="debt-takeaway-textarea"
              aria-describedby="debt-takeaway-rule debt-takeaway-criteria"
              rows="3"
              required
              [value]="debtTakeaway()"
              (input)="onDebtTakeawayInput($event)"
              placeholder="Bạn học được gì từ phiên này?"
              class="block w-full resize-y rounded-lg border border-[var(--ws-border,var(--outline-variant))] bg-[var(--ws-surface-control,var(--surface))] px-3 py-2 text-sm leading-normal placeholder:text-[var(--ws-text-secondary,var(--on-surface-variant))] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
            ></textarea>
            <div id="debt-takeaway-criteria" class="space-y-1 text-[11px] tabular-nums text-[var(--ws-text-secondary,var(--on-surface-variant))]">
              <p class="m-0" [class.text-[var(--ws-accent,var(--primary))]]="debtTakeawayCheck().isValid">
                {{ debtTakeawayCheck().charCount }}/30 ký tự · {{ debtTakeawayCheck().distinctWordCount }}/6 từ khác nhau
              </p>
              @if (!debtTakeawayCheck().hasNoRepeatedChars) {
                <p class="m-0 text-[var(--ws-danger,var(--error))]">Tránh lặp ký tự quá 5 lần</p>
              }
            </div>
          </div>

          <fieldset class="m-0 min-w-0 border-0 p-0">
            <legend class="mb-2 text-xs font-medium">
              Mức độ tự tin
            </legend>
            <div class="grid grid-cols-5 gap-1 rounded-lg border border-[var(--ws-border,var(--outline-variant))] bg-[var(--ws-surface-control,var(--surface))] p-1">
              @for (score of confidenceScores; track score) {
                <button
                  type="button"
                  (click)="debtConfidence.set(score)"
                  [attr.aria-pressed]="debtConfidence() === score"
                  [attr.aria-label]="'Mức độ tự tin ' + score + ' trên 5'"
                  class="takeaway-confidence min-h-7 cursor-pointer rounded-md text-xs font-medium tabular-nums text-[var(--ws-text-secondary,var(--on-surface-variant))] hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))] aria-pressed:font-semibold"
                >
                  {{ score }}
                </button>
              }
            </div>
          </fieldset>

          <button
            type="button"
            data-testid="resolve-takeaway-btn"
            class="min-h-9 w-full rounded-lg border border-transparent bg-[var(--ws-accent,var(--primary))] px-3 text-xs font-semibold text-[var(--ws-accent-contrast,var(--on-primary))] enabled:cursor-pointer enabled:hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ws-accent,var(--primary))] disabled:cursor-not-allowed disabled:border-[var(--ws-border,var(--outline-variant))] disabled:bg-[var(--ws-surface-control,var(--surface))] disabled:text-[var(--ws-text-muted,var(--on-surface-variant))]"
            [disabled]="isSubmitting() || !debtTakeawayCheck().isValid"
            (click)="submitDebt(debt.id)"
          >
            {{ isSubmitting() ? 'Đang lưu…' : 'Lưu và kết thúc phiên' }}
          </button>
        </section>
      }

      <section
        aria-label="Danh sách việc cần làm"
        class="panel-card flex min-h-0 flex-1 flex-col gap-2 rounded-xl p-3"
      >
        <div class="flex items-center justify-between gap-2">
          <h3 class="panel-heading m-0 text-sm font-semibold">
            Danh sách việc cần làm
          </h3>
          <span
            class="text-[11px] tabular-nums"
            style="color: var(--ws-text-secondary, var(--on-surface-variant));"
          >
            {{ progress().completedCount }}/{{ progress().totalCount }}
          </span>
        </div>

        @if (tasks().length === 0) {
          <ff-empty-state
            data-testid="workspace-empty-state"
            icon="calendar"
            surface="workspace"
            title="Chưa có nhiệm vụ hôm nay"
            description="Chọn bài từ danh sách nhiệm vụ hoặc mở lộ trình để xếp lịch học."
            actionLabel="Chọn nhiệm vụ"
            actionRouterLink="/tasks"
            [compact]="true"
          >
            <a
              routerLink="/roadmaps"
              class="inline-flex min-h-9 items-center justify-center rounded-full border border-[var(--ws-border,var(--outline-variant))] bg-transparent px-4 py-1.5 text-xs font-medium text-[var(--ws-text-primary,var(--on-surface))] no-underline transition-colors hover:border-[var(--ws-accent,var(--primary))]"
            >
              Xem lộ trình
            </a>
          </ff-empty-state>
        } @else {
          <!-- Filter Pills -->
          <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label="Lọc nhiệm vụ">
            <button
              type="button"
              (click)="filterMode.set('all')"
              [attr.aria-pressed]="filterMode() === 'all'"
              class="inline-flex min-h-8 cursor-pointer items-center gap-1 rounded-md px-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
              [class]="filterMode() === 'all'
                ? 'bg-[var(--ws-surface-elevated,var(--surface-container-low))] text-[var(--ws-accent,var(--primary))]'
                : 'text-[var(--ws-text-secondary,var(--on-surface-variant))] hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))]'"
            >
              <span>Tất cả</span>
              <span class="font-sans opacity-80">{{ tasks().length }}</span>
            </button>

            <button
              type="button"
              (click)="filterMode.set('todo')"
              [attr.aria-pressed]="filterMode() === 'todo'"
              class="inline-flex min-h-8 cursor-pointer items-center gap-1 rounded-md px-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
              [class]="filterMode() === 'todo'
                ? 'bg-[var(--ws-surface-elevated,var(--surface-container-low))] text-[var(--ws-accent,var(--primary))]'
                : 'text-[var(--ws-text-secondary,var(--on-surface-variant))] hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))]'"
            >
              <span>Cần làm</span>
              <span class="font-sans opacity-80">{{ todoCount() }}</span>
            </button>

            <button
              type="button"
              (click)="filterMode.set('overdue')"
              [attr.aria-pressed]="filterMode() === 'overdue'"
              class="inline-flex min-h-8 cursor-pointer items-center gap-1 rounded-md px-2 text-xs font-medium focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
              [class]="filterMode() === 'overdue'
                ? 'bg-[var(--ws-surface-elevated,var(--surface-container-low))] text-[var(--ws-accent,var(--primary))]'
                : 'text-[var(--ws-text-secondary,var(--on-surface-variant))] hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))]'"
            >
              <span>Quá hạn</span>
              <span class="font-sans opacity-80">{{ overdueCount() }}</span>
            </button>
          </div>

          <!-- Scrollable Task List -->
          <div class="max-h-[26vh] space-y-3 overflow-y-auto pe-0.5 [scrollbar-width:thin]">
            @if (activeSession()) {
              <!-- Group 1: Active session tasks -->
              <div class="space-y-1.5">
                <div class="flex items-center justify-between">
                  <span
                    class="text-[10px] font-semibold uppercase tracking-[0.06em]"
                    style="color: var(--ws-accent, var(--primary));"
                  >
                    Đang học trong phiên
                  </span>
                  <span
                    class="font-sans text-[11px]"
                    style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                  >
                    {{ filteredActiveTasks().length }}
                  </span>
                </div>

                @if (filteredActiveTasks().length === 0) {
                  <p
                    class="m-0 rounded-md border border-dashed border-[var(--ws-border,var(--outline-variant))] px-3 py-2 text-xs"
                    style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                  >
                    Không có nhiệm vụ nào trong phiên khớp bộ lọc hiện tại.
                  </p>
                } @else {
                  <div class="space-y-1.5">
                    @for (task of filteredActiveTasks(); track task.id) {
                      @let isFocused = activeFocusTaskId() === task.id;
                      <div
                        class="rounded-lg border p-2.5 space-y-1.5 transition-colors cursor-pointer"
                        [class]="isFocused
                          ? 'selected-task'
                          : 'border-[var(--ws-accent,var(--primary))]/35 hover:border-[var(--ws-accent,var(--primary))]/70'"
                        (click)="selectFocusTask.emit(task.id)"
                        (keydown.enter)="selectFocusTask.emit(task.id)"
                        tabindex="0"
                        role="button"
                        [attr.aria-pressed]="isFocused"
                        [attr.aria-label]="'Chọn làm mục tiêu chính: ' + task.title"
                      >
                        <div class="flex items-start gap-2">
                          <button
                            type="button"
                            [disabled]="togglingTaskId() === task.id || task.status === 'CANCELLED'"
                            (click)="onToggleCompleteClick($event, task)"
                            [attr.aria-label]="
                              task.status === 'COMPLETED'
                                ? 'Mở lại nhiệm vụ: ' + task.title
                                : 'Đánh dấu hoàn thành: ' + task.title
                            "
                            [attr.aria-pressed]="task.status === 'COMPLETED'"
                            class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-[3px] border transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
                            [class]="task.status === 'COMPLETED'
                              ? 'border-[var(--ws-accent,var(--primary))] bg-[var(--ws-accent,var(--primary))] text-[var(--on-primary)]'
                              : 'border-[var(--outline)] bg-transparent text-transparent hover:border-[var(--ws-accent,var(--primary))]'"
                          >
                            <lucide-icon name="check" [size]="14" aria-hidden="true"></lucide-icon>
                          </button>

                          <div class="min-w-0 flex-1 space-y-0.5">
                            <div class="flex flex-wrap items-center gap-1.5">
                              <span
                                class="text-xs font-medium leading-snug"
                                [class.line-through]="task.status === 'COMPLETED'"
                                [class.opacity-60]="task.status === 'COMPLETED'"
                              >
                                {{ task.title }}
                              </span>
                              <span
                                appBadge
                                [variant]="task.status === 'COMPLETED' ? 'success' : 'secondary'"
                                class="rounded-[2px] px-1.5 py-0 text-[10px]"
                              >
                                {{ statusLabel(task.status) }}
                              </span>
                              @if (task.is_overdue && task.status !== 'COMPLETED') {
                                <span appBadge variant="destructive" class="rounded-[2px] px-1.5 py-0 text-[10px]">
                                  Quá hạn
                                </span>
                              }
                            </div>

                            <div
                              class="flex flex-wrap items-center gap-1.5 text-[11px]"
                              style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                            >
                              @if (task.roadmap_title) {
                                <span class="max-w-[140px] truncate">{{ task.roadmap_title }}</span>
                                <span>&bull;</span>
                              }
                              <span class="font-sans">{{ task.estimated_minutes }} phút</span>
                            </div>
                          </div>
                        </div>

                        @if (hasTaskResources(task)) {
                          <div
                            class="pl-6"
                            data-testid="active-task-resources"
                            (click)="$event.stopPropagation()"
                            (keydown)="$event.stopPropagation()"
                          >
                            <ff-task-resource-list
                              [resources]="task.learning_resources"
                              mode="chips"
                              [maxVisible]="2"
                            />
                          </div>
                        }
                      </div>
                    }
                  </div>
                }
              </div>

              <!-- Group 2: Remaining queue -->
              <div class="space-y-1.5">
                <div class="flex items-center justify-between">
                  <span
                    class="text-[10px] font-semibold uppercase tracking-[0.06em]"
                    style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                  >
                    Hàng đợi còn lại
                  </span>
                  <span
                    class="font-sans text-[11px]"
                    style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                  >
                    {{ filteredRemainingTasks().length }}
                  </span>
                </div>

                @if (filteredRemainingTasks().length === 0) {
                  <p
                    class="m-0 rounded-md border border-dashed border-[var(--ws-border,var(--outline-variant))] px-3 py-2 text-xs"
                    style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                  >
                    Không còn nhiệm vụ nào khác trong hàng đợi phù hợp bộ lọc.
                  </p>
                } @else {
                  <div class="space-y-1.5">
                    @for (task of filteredRemainingTasks(); track task.id) {
                      <div
                        class="rounded-lg border border-[var(--ws-border,var(--outline-variant))] p-2.5 space-y-1.5 opacity-85 transition-opacity hover:opacity-100 cursor-pointer"
                        (click)="attemptSwitchOutsideTask.emit(task)"
                        (keydown.enter)="attemptSwitchOutsideTask.emit(task)"
                        tabindex="0"
                        role="button"
                        [attr.aria-label]="'Nhiệm vụ ngoài phiên: ' + task.title"
                      >
                        <div class="flex items-start gap-2">
                          <button
                            type="button"
                            [disabled]="togglingTaskId() === task.id || task.status === 'CANCELLED'"
                            (click)="onToggleCompleteClick($event, task)"
                            [attr.aria-label]="
                              task.status === 'COMPLETED'
                                ? 'Mở lại nhiệm vụ: ' + task.title
                                : 'Đánh dấu hoàn thành: ' + task.title
                            "
                            [attr.aria-pressed]="task.status === 'COMPLETED'"
                            class="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-[3px] border transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
                            [class]="task.status === 'COMPLETED'
                              ? 'border-[var(--ws-accent,var(--primary))] bg-[var(--ws-accent,var(--primary))] text-[var(--on-primary)]'
                              : 'border-[var(--outline)] bg-transparent text-transparent hover:border-[var(--ws-accent,var(--primary))]'"
                          >
                            <lucide-icon name="check" [size]="14" aria-hidden="true"></lucide-icon>
                          </button>

                          <div class="min-w-0 flex-1 space-y-0.5">
                            <div class="flex flex-wrap items-center gap-1.5">
                              <span
                                class="text-xs font-medium leading-snug"
                                [class.line-through]="task.status === 'COMPLETED'"
                                [class.opacity-60]="task.status === 'COMPLETED'"
                              >
                                {{ task.title }}
                              </span>
                              @if (task.is_overdue && task.status !== 'COMPLETED') {
                                <span appBadge variant="destructive" class="rounded-[2px] px-1.5 py-0 text-[10px]">
                                  Quá hạn
                                </span>
                              }
                              @if (task.is_blocked) {
                                <span
                                  appBadge
                                  variant="outline"
                                  class="rounded-[2px] border-[var(--ws-warning,var(--warning))]/60 px-1.5 py-0 text-[10px] text-[var(--ws-warning,var(--warning))]"
                                >
                                  Bị chặn
                                </span>
                              }
                            </div>

                            <div
                              class="flex flex-wrap items-center gap-1.5 text-[11px]"
                              style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                            >
                              @if (task.roadmap_title) {
                                <span class="max-w-[140px] truncate">{{ task.roadmap_title }}</span>
                                <span>&bull;</span>
                              }
                              <span class="font-sans">{{ task.estimated_minutes }} phút</span>
                            </div>
                          </div>
                        </div>

                        @if (hasTaskResources(task)) {
                          <div
                            class="pl-6"
                            data-testid="remaining-task-resources"
                            (click)="$event.stopPropagation()"
                            (keydown)="$event.stopPropagation()"
                          >
                            <ff-task-resource-list
                              [resources]="task.learning_resources"
                              mode="chips"
                              [maxVisible]="2"
                            />
                          </div>
                        }
                      </div>
                    }
                  </div>
                }
              </div>
            } @else {
              <!-- No Active Session Mode: Task Selection Checkboxes -->
              @if (filteredTasks().length === 0) {
                <p
                  class="m-0 rounded-md border border-dashed border-[var(--ws-border,var(--outline-variant))] px-3 py-4 text-center text-xs"
                  style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                >
                  Không có nhiệm vụ nào phù hợp với bộ lọc đã chọn.
                </p>
              } @else {
                <div class="space-y-1.5">
                  @for (task of filteredTasks(); track task.id) {
                    @let disabledReason = getSelectDisabledReason(task);
                    @let selected = isTaskSelected(task.id);
                    <div
                      class="rounded-lg border p-2.5 space-y-1.5 transition-colors"
                      [class]="selected
                        ? 'selected-task'
                        : disabledReason
                          ? 'border-[var(--ws-border,var(--outline-variant))] opacity-70'
                          : 'border-[var(--ws-border,var(--outline-variant))] hover:border-[var(--ws-accent,var(--primary))]/50'"
                    >
                      <div class="flex items-start gap-2">
                        <label
                          class="flex min-w-0 flex-1 items-start gap-2"
                          [class.cursor-pointer]="!disabledReason"
                          [class.cursor-not-allowed]="!!disabledReason"
                        >
                          <input
                            type="checkbox"
                            [checked]="selected"
                            [disabled]="!!disabledReason"
                            (change)="toggleSelectTask.emit(task.id)"
                            [attr.aria-label]="'Chọn nhiệm vụ vào phiên học: ' + task.title"
                            class="mt-0.5 h-4 w-4 shrink-0 rounded-[2px] border border-[var(--outline)] accent-[var(--ws-accent,var(--primary))] disabled:cursor-not-allowed"
                          />
                          <div class="min-w-0 flex-1 space-y-0.5">
                            <div class="flex flex-wrap items-center gap-1.5">
                              <span
                                class="text-xs font-medium leading-snug"
                                [class.line-through]="task.status === 'COMPLETED'"
                                [class.opacity-60]="task.status === 'COMPLETED'"
                              >
                                {{ task.title }}
                              </span>
                              @if (task.is_overdue && task.status !== 'COMPLETED') {
                                <span appBadge variant="destructive" class="rounded-[2px] px-1.5 py-0 text-[10px]">
                                  Quá hạn
                                </span>
                              }
                              @if (disabledReason) {
                                <span
                                  appBadge
                                  variant="outline"
                                  class="rounded-[2px] border-[var(--ws-border,var(--outline-variant))] px-1.5 py-0 text-[10px]"
                                >
                                  {{ disabledReason }}
                                </span>
                              }
                            </div>

                            <div
                              class="flex flex-wrap items-center gap-1.5 text-[11px]"
                              style="color: var(--ws-text-secondary, var(--on-surface-variant));"
                            >
                              @if (task.roadmap_title) {
                                <span class="max-w-[140px] truncate">{{ task.roadmap_title }}</span>
                                <span>&bull;</span>
                              }
                              <span class="font-sans">{{ task.estimated_minutes }} phút</span>
                              @if (task.scheduled_date) {
                                <span>&bull;</span>
                                <span>{{ task.scheduled_date }}</span>
                              }
                            </div>
                          </div>
                        </label>

                        <button
                          type="button"
                          [disabled]="togglingTaskId() === task.id || task.status === 'CANCELLED'"
                          (click)="toggleTaskComplete.emit(task)"
                          [attr.aria-label]="
                            task.status === 'COMPLETED'
                              ? 'Mở lại nhiệm vụ: ' + task.title
                              : 'Hoàn thành nhanh nhiệm vụ: ' + task.title
                          "
                          [attr.aria-pressed]="task.status === 'COMPLETED'"
                          class="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded border transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-40"
                          [class]="task.status === 'COMPLETED'
                            ? 'border-[var(--ws-accent,var(--primary))] bg-[var(--ws-accent,var(--primary))] text-[var(--on-primary)]'
                            : 'border-[var(--ws-border,var(--outline-variant))] opacity-75 hover:border-[var(--ws-accent,var(--primary))] hover:opacity-100'"
                        >
                          <lucide-icon name="check-circle-2" [size]="14" aria-hidden="true"></lucide-icon>
                        </button>
                      </div>

                      @if (hasTaskResources(task)) {
                        <div
                          class="pl-6"
                          data-testid="today-queue-task-resources"
                          (click)="$event.stopPropagation()"
                          (keydown)="$event.stopPropagation()"
                        >
                          <ff-task-resource-list
                            [resources]="task.learning_resources"
                            mode="chips"
                            [maxVisible]="2"
                          />
                        </div>
                      }
                    </div>
                  }
                </div>
              }
            }
          </div>
        }
      </section>

      <section
        aria-label="Công cụ nhanh"
        class="panel-card rounded-xl p-3"
      >
        <header class="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h3 class="panel-heading m-0 text-sm font-semibold">Công cụ nhanh</h3>
          <div class="flex items-center gap-1" role="group" aria-label="Điều khiển không gian học">
            <button
              type="button"
              appButton
              variant="ghost"
              size="icon"
              class="size-8 rounded-md opacity-80 hover:opacity-100"
              aria-label="Làm mới dữ liệu"
              title="Làm mới"
              [disabled]="isLoading()"
              (click)="refreshWorkspace.emit()"
            >
              <lucide-icon
                name="rotate-cw"
                [size]="14"
                [class.animate-spin]="isLoading()"
                aria-hidden="true"
              ></lucide-icon>
            </button>

            <button
              type="button"
              appButton
              variant="ghost"
              size="icon"
              class="size-8 rounded-md"
              [class.bg-[var(--ws-accent,var(--primary))]/15]="focusMode()"
              [style.color]="focusMode() ? 'var(--ws-accent, var(--primary))' : 'inherit'"
              aria-label="Chế độ tập trung"
              [attr.aria-pressed]="focusMode()"
              [title]="focusMode() ? 'Tắt chế độ tập trung' : 'Bật chế độ tập trung'"
              (click)="toggleFocusMode.emit()"
            >
              <lucide-icon
                [name]="focusMode() ? 'eye-off' : 'focus'"
                [size]="14"
                aria-hidden="true"
              ></lucide-icon>
            </button>

            <button
              type="button"
              appButton
              variant="ghost"
              size="icon"
              class="size-8 rounded-md opacity-80 hover:opacity-100"
              aria-label="Toàn màn hình"
              [attr.aria-pressed]="isFullscreen()"
              [title]="isFullscreen() ? 'Thoát toàn màn hình' : 'Toàn màn hình'"
              (click)="toggleFullscreen.emit()"
            >
              <lucide-icon
                [name]="isFullscreen() ? 'minimize-2' : 'maximize-2'"
                [size]="14"
                aria-hidden="true"
              ></lucide-icon>
            </button>
          </div>
        </header>

        @if (activeTool() === null) {
          <nav aria-label="Lưới công cụ không gian học" class="grid grid-cols-[minmax(max-content,1fr)_minmax(0,1fr)] gap-1">
            <!-- 1. Âm thanh -->
            <button
              type="button"
              (click)="toggleTool.emit('audio')"
              [attr.aria-expanded]="false"
              aria-label="Âm thanh & Nhạc nền"
              class="relative flex min-h-10 min-w-0 cursor-pointer items-center gap-1.5 rounded-lg px-1.5 py-2 text-left text-xs font-medium transition-colors hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
            >
              <lucide-icon [name]="isMuted() ? 'volume-x' : 'volume-2'" [size]="16" class="shrink-0" aria-hidden="true"></lucide-icon>
              <span class="truncate">Âm thanh</span>
              @if (isAnySoundPlaying() && !isMuted()) {
                <span
                  class="ml-auto h-2 w-2 rounded-full shrink-0"
                  style="background: var(--ws-accent, #246B4A);"
                  aria-hidden="true"
                ></span>
              }
            </button>

            <!-- 2. Bối cảnh -->
            <button
              type="button"
              (click)="toggleTool.emit('scene')"
              [attr.aria-expanded]="false"
              aria-label="Bối cảnh không gian"
              class="relative flex min-h-10 min-w-0 cursor-pointer items-center gap-1.5 rounded-lg px-1.5 py-2 text-left text-xs font-medium transition-colors hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
            >
              <lucide-icon name="palette" [size]="16" class="shrink-0" aria-hidden="true"></lucide-icon>
              <span class="truncate">Bối cảnh</span>
            </button>

            <!-- 3. Chặn sao nhãng -->
            <button
              type="button"
              (click)="toggleTool.emit('shield')"
              [attr.aria-expanded]="false"
              aria-label="Chặn sao nhãng"
              class="relative flex min-h-10 min-w-0 cursor-pointer items-center gap-1.5 rounded-lg px-1.5 py-2 text-left text-xs font-medium transition-colors hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
            >
              <lucide-icon name="shield" [size]="16" class="shrink-0" aria-hidden="true"></lucide-icon>
              <span class="whitespace-nowrap">Chặn sao nhãng</span>
              @if (tabGuardEnabled() && activeSession()) {
                <span
                  class="ml-auto shrink-0 rounded-full px-1 font-sans text-[10px] font-semibold tabular-nums"
                  style="background: color-mix(in srgb, var(--ws-accent, #246B4A) 15%, transparent); color: var(--ws-accent, #246B4A);"
                  aria-hidden="true"
                >
                  {{ focusScore() }}
                </span>
              }
            </button>

            <!-- 4. Đồng hồ -->
            <button
              type="button"
              (click)="toggleTool.emit('clock')"
              [attr.aria-expanded]="false"
              aria-label="Giao diện đồng hồ"
              class="relative flex min-h-10 min-w-0 cursor-pointer items-center gap-1.5 rounded-lg px-1.5 py-2 text-left text-xs font-medium transition-colors hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))] focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
            >
              <lucide-icon name="clock" [size]="16" class="shrink-0" aria-hidden="true"></lucide-icon>
              <span class="truncate">Đồng hồ</span>
            </button>

            <!-- 5. Ghi chú nhanh -->
            <button
              type="button"
              (click)="toggleNotesPanel.emit()"
              [attr.aria-pressed]="notesPanelOpen()"
              aria-label="Ghi chú nhanh"
              class="relative col-span-2 flex min-h-10 cursor-pointer items-center gap-1.5 rounded-lg px-1.5 py-2 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-[var(--ws-accent,var(--primary))]"
              [class]="notesPanelOpen()
                ? 'bg-[var(--ws-surface-elevated,var(--surface-container-low))] text-[var(--ws-accent,var(--primary))]'
                : 'hover:bg-[var(--ws-surface-elevated,var(--surface-container-low))]'"
            >
              <lucide-icon name="sticky-note" [size]="16" class="shrink-0" aria-hidden="true"></lucide-icon>
              <span>Ghi chú nhanh</span>
              @if (notesCount() > 0) {
                <span
                  class="inline-flex min-w-[1.25rem] items-center justify-center rounded-full px-1.5 text-[10px] font-semibold tabular-nums"
                  [class]="notesPanelOpen()
                    ? 'bg-[var(--on-primary)] text-[var(--ws-accent,var(--primary))]'
                    : 'bg-[var(--surface-container-high)] text-[var(--on-surface)]'"
                >
                  {{ notesCount() }}
                </span>
              }
            </button>
          </nav>
        } @else {
          <div class="max-h-[40vh] overflow-y-auto">
            <ng-content select="[left-tool-panel]"></ng-content>
          </div>
        }
      </section>
    </aside>
  `,
})
export class WorkspaceLeftPanelComponent {
  readonly progress = input.required<TodayProgressSummary>();
  readonly completedPomodorosToday = input<number>(0);
  readonly localDate = input<string>('');
  readonly tasks = input.required<TaskResponse[]>();
  readonly activeSession = input<StudySessionResponse | null>(null);
  readonly activeSessionTasks = input<TaskResponse[]>([]);
  readonly pendingTakeawaySession = input<StudySessionResponse | null>(null);
  readonly debtDate = (startedAt: string): string =>
    new Date(startedAt).toLocaleDateString('vi-VN');
  readonly selectedTaskIds = input.required<string[]>();
  readonly isSubmitting = input<boolean>(false);
  readonly togglingTaskId = input<string | null>(null);
  readonly isLoading = input<boolean>(false);
  readonly isFullscreen = input<boolean>(false);
  readonly focusMode = input<boolean>(false);
  readonly activeFocusTaskId = input<string | null>(null);
  readonly activeTool = input<WorkspaceToolPopover>(null);
  readonly isAnySoundPlaying = input<boolean>(false);
  readonly isMuted = input<boolean>(false);
  readonly tabGuardEnabled = input<boolean>(false);
  readonly focusScore = input<number>(100);
  readonly notesPanelOpen = input<boolean>(false);
  readonly notesCount = input<number>(0);

  readonly toggleSelectTask = output<string>();
  readonly toggleTaskComplete = output<TaskResponse>();
  readonly resolveDebt = output<{ sessionId: string; takeaway: string; selfConfidence: number }>();
  readonly collapsePanel = output<void>();
  readonly refreshWorkspace = output<void>();
  readonly toggleFullscreen = output<void>();
  readonly toggleFocusMode = output<void>();
  readonly selectFocusTask = output<string>();
  readonly attemptSwitchOutsideTask = output<TaskResponse>();
  readonly toggleTool = output<Exclude<WorkspaceToolPopover, null>>();
  readonly toggleNotesPanel = output<void>();

  protected readonly confidenceScores = [1, 2, 3, 4, 5] as const;
  protected readonly targetPomodoros = TARGET_POMODOROS_PER_DAY;

  readonly filterMode = signal<TaskFilterMode>('all');

  readonly debtTakeaway = signal<string>('');
  readonly debtConfidence = signal<number>(3);

  readonly debtTakeawayCheck = computed(() => evaluateTakeawayCheck(this.debtTakeaway()));

  readonly formattedLocalDate = computed<string>(() => {
    const raw = this.localDate().trim();
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
    return match ? `${match[3]}/${match[2]}/${match[1]}` : raw;
  });

  readonly clampedPercentage = computed(() =>
    Math.max(0, Math.min(100, Math.round(this.progress().percentage)))
  );

  readonly todoCount = computed(
    () =>
      this.tasks().filter((t) => t.status !== 'COMPLETED' && t.status !== 'CANCELLED').length
  );

  readonly overdueCount = computed(
    () =>
      this.tasks().filter(
        (t) => t.is_overdue && t.status !== 'COMPLETED' && t.status !== 'CANCELLED'
      ).length
  );

  readonly filteredTasks = computed<TaskResponse[]>(() => this.applyFilter(this.tasks()));

  readonly filteredActiveTasks = computed<TaskResponse[]>(() =>
    this.applyFilter(this.activeSessionTasks())
  );

  readonly filteredRemainingTasks = computed<TaskResponse[]>(() => {
    const activeIds = new Set(this.activeSessionTasks().map((t) => t.id));
    return this.filteredTasks().filter((t) => !activeIds.has(t.id));
  });

  private readonly selectedRoadmapId = computed<string | null>(() => {
    const selectedIds = this.selectedTaskIds();
    if (selectedIds.length === 0) return null;
    const firstSelected = this.tasks().find((t) => selectedIds.includes(t.id));
    return firstSelected?.roadmap_id ?? null;
  });

  isTaskSelected(taskId: string): boolean {
    return this.selectedTaskIds().includes(taskId);
  }

  getSelectDisabledReason(task: TaskResponse): string | null {
    if (task.status === 'COMPLETED') return 'Đã hoàn thành';
    if (task.status === 'CANCELLED') return 'Đã hủy';
    if (task.is_blocked) return 'Bị chặn';
    const lockedRoadmapId = this.selectedRoadmapId();
    if (lockedRoadmapId && task.roadmap_id !== lockedRoadmapId && !this.isTaskSelected(task.id)) {
      return 'Khác lộ trình';
    }
    return null;
  }

  statusLabel(status: string): string {
    switch (status) {
      case 'COMPLETED':
        return 'Hoàn thành';
      case 'IN_PROGRESS':
        return 'Đang học';
      case 'CANCELLED':
        return 'Đã hủy';
      case 'SKIPPED':
        return 'Bỏ qua';
      default:
        return 'Chờ thực hiện';
    }
  }

  hasTaskResources(task: TaskResponse): boolean {
    return normalizeTaskResources(task.learning_resources).length > 0;
  }

  onToggleCompleteClick(event: Event, task: TaskResponse): void {
    event.stopPropagation();
    this.toggleTaskComplete.emit(task);
  }

  onDebtTakeawayInput(event: Event): void {
    const target = event.target as HTMLTextAreaElement | null;
    this.debtTakeaway.set(target?.value ?? '');
  }

  submitDebt(sessionId: string): void {
    if (!this.debtTakeawayCheck().isValid || this.isSubmitting()) return;
    this.resolveDebt.emit({
      sessionId,
      takeaway: this.debtTakeaway().trim(),
      selfConfidence: this.debtConfidence(),
    });
  }

  private applyFilter(list: TaskResponse[]): TaskResponse[] {
    const mode = this.filterMode();
    if (mode === 'todo') {
      return list.filter((t) => t.status !== 'COMPLETED' && t.status !== 'CANCELLED');
    }
    if (mode === 'overdue') {
      return list.filter(
        (t) => t.is_overdue && t.status !== 'COMPLETED' && t.status !== 'CANCELLED'
      );
    }
    return list;
  }
}
