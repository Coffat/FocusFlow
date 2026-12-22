import {
  ChangeDetectionStrategy,
  Component,
  computed,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  Archive,
  History,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PauseCircle,
  PlayCircle,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-angular';
import {
  ActivePauseItemResponse,
  DisruptionCategory,
  OverdueRevisePayload,
  PauseRoadmapRequest,
  PauseRoadmapSubmitPayload,
  ResumeRoadmapSubmitPayload,
  RoadmapResponse,
  ScheduleApiError,
  ScheduleChangeLogItemResponse,
  SoftOverflowWarningSchema,
  formatChangeActionVi,
  formatFullDateVi,
  getRoadmapAccent,
} from '../models/schedule.model';
import { addDaysToIsoDateUtc, formatIsoDateInTimeZone } from '../../../shared/utils/date-time';

type PendingDominoAction =
  | { kind: 'pause'; roadmapId: string; request: PauseRoadmapRequest }
  | { kind: 'resume'; roadmapId: string };

type AdaptationTab = 'optimize' | 'pause' | 'history';

@Component({
  selector: 'ff-schedule-adaptation-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Dialog, FormsModule, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Archive,
        History,
        PauseCircle,
        PlayCircle,
        RefreshCw,
        SlidersHorizontal,
        Sparkles,
      }),
    },
  ],
  styles: [`
    :host ::ng-deep .ff-schedule-dialog {
      border: 1px solid var(--outline-variant);
      border-radius: 14px;
      overflow: hidden;
      box-shadow: 0 20px 50px -20px rgba(27, 28, 28, 0.22);
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-header {
      padding: 18px 22px 14px;
      border-bottom: 1px solid var(--hairline);
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-content {
      padding: 16px 22px 18px;
    }
    :host ::ng-deep .ff-schedule-dialog .p-dialog-footer {
      padding: 12px 22px 16px;
      border-top: 1px solid var(--hairline);
      background: var(--surface);
    }
  `],
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="onDialogVisibleChange($event)"
      [modal]="true"
      [dismissableMask]="true"
      [closeOnEscape]="true"
      [draggable]="false"
      [resizable]="false"
      styleClass="ff-schedule-dialog"
      [style]="{
        width: 'min(94vw, 640px)',
        maxHeight: '88vh',
        background: 'var(--surface-container-lowest)',
        color: 'var(--on-surface)'
      }"
      [contentStyle]="{ overflowY: 'auto' }"
      data-testid="schedule-adaptation-dialog"
    >
      <ng-template #header>
        <div>
          <span class="text-[11px] font-medium uppercase tracking-wider text-[var(--on-surface-variant)] block mb-0.5">
            Điều phối &amp; Thích ứng
          </span>
          <h2 class="text-lg font-sans font-normal text-[var(--on-surface)]">
            Điều chỉnh thời khóa biểu
          </h2>
        </div>
      </ng-template>

      <div class="space-y-4 pt-1 pb-2">
        <!-- Soft Overflow / Error Alerts -->
        @if (showSoftOverflowPanel() && error(); as err) {
          <div
            role="alert"
            aria-live="polite"
            data-testid="domino-soft-overflow-panel"
            class="p-3.5 rounded-lg border border-[var(--warning)]/40 bg-[var(--warning-soft)] text-xs text-[var(--on-surface)] space-y-2.5"
          >
            <div class="flex items-start gap-2 text-[var(--warning)] font-semibold">
              <lucide-icon name="alert-triangle" [size]="15" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
              <span>Nới thêm ≤ 30 phút cuối ngày — Cần xác nhận</span>
            </div>

            <p class="text-[11px] text-[var(--on-surface)] leading-relaxed">
              {{ err.message }}
            </p>

            @if (softOverflowWarnings().length > 0) {
              <ul class="list-disc pl-4 space-y-1 text-[11px] text-[var(--on-surface-variant)]">
                @for (w of softOverflowWarnings(); track w.task_index + '-' + w.scheduled_date) {
                  <li>
                    <strong class="text-[var(--on-surface)]">{{ w.task_title }}</strong>
                    @if (w.scheduled_date) {
                      <span class="ff-tabular"> ({{ w.scheduled_date }})</span>
                    }
                    : <span class="ff-tabular font-semibold text-[var(--warning)]">+{{ w.overflow_minutes }} phút</span>
                    — {{ w.message }}
                  </li>
                }
              </ul>
            }

            <label class="flex items-start gap-2 text-[11px] text-[var(--on-surface)] cursor-pointer pt-1">
              <input
                type="checkbox"
                data-testid="domino-soft-overflow-confirm-checkbox"
                [ngModel]="softOverflowConfirmed()"
                (ngModelChange)="softOverflowConfirmed.set($event)"
                class="mt-0.5 h-3.5 w-3.5 accent-[var(--warning)] shrink-0"
              />
              <span>
                Tôi hiểu và xác nhận cho phép nới thêm ≤ 30 phút ở phiên cuối ngày để tự động điều chỉnh lịch.
              </span>
            </label>

            <button
              type="button"
              class="btn-pill-action primary w-full"
              [disabled]="submitting() || !softOverflowConfirmed() || !pendingDominoAction()"
              (click)="onConfirmSoftOverflow()"
              data-testid="domino-soft-overflow-confirm-btn"
            >
              <lucide-icon name="alert-triangle" [size]="13" aria-hidden="true"></lucide-icon>
              <span>
                {{
                  pendingDominoAction()?.kind === 'resume'
                    ? 'Xác nhận nới giờ & Tiếp tục lộ trình'
                    : 'Xác nhận nới giờ & Tạm dừng lộ trình'
                }}
              </span>
            </button>
          </div>
        } @else if (!isSoftOverflowError() && error(); as err) {
          <div
            role="alert"
            aria-live="polite"
            data-testid="adaptation-dialog-error"
            class="p-3 rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] text-xs text-[var(--error)] space-y-1"
          >
            <div>{{ err.message }}</div>
            @if (err.violations.length > 0) {
              <ul class="list-disc pl-4 space-y-0.5 text-[11px]">
                @for (v of err.violations; track v) {
                  <li>{{ v }}</li>
                }
              </ul>
            }
          </div>
        }

        <!-- Unified Roadmap Selector + Compact Reschedule Budget Line -->
        <section class="space-y-2.5 pb-3 border-b border-[var(--hairline)]" aria-label="Lộ trình áp dụng và ngân sách dời lịch">
          @if (activeRoadmaps().length === 0) {
            <p class="text-xs text-[var(--on-surface-variant)]">
              Chưa có lộ trình nào đang học.
            </p>
          } @else {
            <div class="space-y-1.5">
              <label for="adapt-roadmap-select" class="block text-xs font-medium text-[var(--on-surface)]">
                Lộ trình áp dụng
              </label>
              <select
                id="adapt-roadmap-select"
                [ngModel]="selectedActiveRoadmapId()"
                (ngModelChange)="onSelectedRoadmapChange($event)"
                class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-3 text-xs focus:outline-none focus:border-[var(--primary)]"
              >
                @for (rm of activeRoadmaps(); track rm.id) {
                  <option [value]="rm.id">
                    {{ rm.title }}
                    @if (getOverdueCount(rm.id) > 0) {
                      ({{ getOverdueCount(rm.id) }} quá hạn)
                    }
                  </option>
                }
              </select>
            </div>

            @if (selectedActiveRoadmap(); as rm) {
              <div class="space-y-1.5 pt-0.5">
                <div class="flex items-center justify-between gap-2 text-xs">
                  <div class="flex items-center gap-1.5 text-[var(--on-surface-variant)]">
                    <span
                      class="w-2 h-2 rounded-full shrink-0"
                      [style.background-color]="getAccent(rm.id)"
                      aria-hidden="true"
                    ></span>
                    <span>Ngân sách dời lịch tuần</span>
                  </div>
                  <span
                    class="ff-tabular font-medium"
                    [style.color]="
                      rm.weekly_reschedule_remaining <= 0
                        ? 'var(--error)'
                        : rm.weekly_reschedule_remaining === 1
                          ? 'var(--warning)'
                          : 'var(--primary)'
                    "
                  >
                    Còn {{ rm.weekly_reschedule_remaining }}/{{ rm.weekly_reschedule_budget }} lượt
                  </span>
                </div>
                <div class="h-1 w-full rounded-full bg-[var(--surface-container-high)] overflow-hidden">
                  <div
                    class="h-full transition-all duration-200"
                    [style.width.%]="getBudgetPercent(rm)"
                    [style.background-color]="
                      rm.weekly_reschedule_remaining <= 0
                        ? 'var(--error)'
                        : rm.weekly_reschedule_remaining === 1
                          ? 'var(--warning)'
                          : 'var(--primary)'
                    "
                  ></div>
                </div>
              </div>
            }
          }
        </section>

        <!-- 3 Clean Underline Tabs -->
        <div
          class="flex items-center gap-5 border-b border-[var(--hairline)]"
          role="tablist"
          aria-label="Phân mục điều chỉnh lịch"
        >
          <button
            type="button"
            role="tab"
            data-testid="adaptation-tab-optimize"
            [attr.aria-selected]="activeTab() === 'optimize'"
            (click)="activeTab.set('optimize')"
            class="pb-2.5 text-xs font-medium border-b-2 transition-colors cursor-pointer bg-transparent border-x-0 border-t-0 -mb-px whitespace-nowrap"
            [class]="
              activeTab() === 'optimize'
                ? 'border-[var(--primary)] text-[var(--on-surface)] font-semibold'
                : 'border-transparent text-[var(--on-surface-variant)] hover:text-[var(--on-surface)]'
            "
          >
            Tối ưu &amp; Quá hạn
          </button>

          <button
            type="button"
            role="tab"
            data-testid="adaptation-tab-pause"
            [attr.aria-selected]="activeTab() === 'pause'"
            (click)="activeTab.set('pause')"
            class="pb-2.5 text-xs font-medium border-b-2 transition-colors cursor-pointer bg-transparent border-x-0 border-t-0 -mb-px whitespace-nowrap inline-flex items-center gap-1.5"
            [class]="
              activeTab() === 'pause'
                ? 'border-[var(--primary)] text-[var(--on-surface)] font-semibold'
                : 'border-transparent text-[var(--on-surface-variant)] hover:text-[var(--on-surface)]'
            "
          >
            <span>Tạm dừng</span>
            @if (pausedRoadmaps().length > 0) {
              <span class="ff-tabular text-[11px] text-[var(--warning)] font-semibold">
                ({{ pausedRoadmaps().length }})
              </span>
            }
          </button>

          <button
            type="button"
            role="tab"
            data-testid="adaptation-tab-history"
            [attr.aria-selected]="activeTab() === 'history'"
            (click)="activeTab.set('history')"
            class="pb-2.5 text-xs font-medium border-b-2 transition-colors cursor-pointer bg-transparent border-x-0 border-t-0 -mb-px whitespace-nowrap"
            [class]="
              activeTab() === 'history'
                ? 'border-[var(--primary)] text-[var(--on-surface)] font-semibold'
                : 'border-transparent text-[var(--on-surface-variant)] hover:text-[var(--on-surface)]'
            "
          >
            Lịch sử
          </button>
        </div>

        <!-- Tab 1: Tối ưu & Quá hạn -->
        @if (activeTab() === 'optimize') {
          <div class="divide-y divide-[var(--hairline)]" role="tabpanel" aria-label="Tối ưu và Quá hạn">
            <!-- Batch Backlog Today -->
            <section class="py-3 first:pt-1 space-y-2.5">
              <div class="flex items-start justify-between gap-2">
                <div class="space-y-0.5">
                  <h3 class="text-xs font-semibold text-[var(--on-surface)]">
                    Đưa toàn bộ nhiệm vụ hôm nay về Hàng chờ
                  </h3>
                  <p class="text-[11px] text-[var(--on-surface-variant)] leading-relaxed">
                    Hiện có <strong class="ff-tabular text-[var(--on-surface)]">{{ todayIncompleteCount() }}</strong> nhiệm vụ chưa hoàn thành hôm nay.
                  </p>
                </div>
                <lucide-icon name="archive" [size]="15" class="text-[var(--on-surface-variant)] shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
              </div>

              @if (hasStalledTodayTasks()) {
                <label class="flex items-start gap-2 text-[11px] text-[var(--sched-slate,#475569)] cursor-pointer">
                  <input
                    type="checkbox"
                    [ngModel]="allowStalledBatch()"
                    (ngModelChange)="allowStalledBatch.set($event)"
                    class="mt-0.5 h-3.5 w-3.5 accent-[var(--sched-slate,#475569)] shrink-0"
                  />
                  <span>Bao gồm cả nhiệm vụ đang bị trì hoãn nhiều lần trong lần chuyển này</span>
                </label>
              }

              <button
                type="button"
                class="btn-pill-action outline w-full"
                [disabled]="submitting() || todayIncompleteCount() === 0"
                (click)="batchBacklog.emit(allowStalledBatch())"
                data-testid="adaptation-batch-backlog-btn"
              >
                <lucide-icon name="archive" [size]="13" aria-hidden="true"></lucide-icon>
                <span>Đưa {{ todayIncompleteCount() }} nhiệm vụ hôm nay về Hàng chờ</span>
              </button>
            </section>

            <!-- Reoptimize (0 lượt AI) & Overdue AI Recovery -->
            @if (activeRoadmaps().length > 0) {
              <section class="py-4 space-y-3">
                <div class="space-y-1.5">
                  <button
                    type="button"
                    class="btn-pill-action primary w-full"
                    [disabled]="submitting() || !selectedActiveRoadmapId()"
                    (click)="reoptimize.emit(selectedActiveRoadmapId())"
                    data-testid="adaptation-reoptimize-btn"
                  >
                    <lucide-icon name="refresh-cw" [size]="13" aria-hidden="true"></lucide-icon>
                    <span>Tối ưu lại lịch (0 lượt AI)</span>
                  </button>
                  <p class="text-[11px] text-[var(--on-surface-variant)]">
                    Chỉ tạo <strong class="ff-tabular text-[var(--on-surface)]">Bản nháp</strong> để bạn xem So sánh thay đổi &amp; bấm Áp dụng.
                  </p>
                </div>

                <div class="pt-3 border-t border-[var(--hairline-subtle)] space-y-1.5">
                  @if (selectedRoadmapOverdueCount() > 0) {
                    <fieldset class="border-0 p-0 m-0 pb-3">
                      <legend class="text-xs font-medium text-[var(--on-surface)] p-0 mb-1.5">
                        Vì sao bạn bị trễ? <span class="font-normal text-[var(--on-surface-variant)]">(không bắt buộc)</span>
                      </legend>
                      <div class="flex flex-wrap gap-2">
                        @for (reason of disruptionReasons; track reason.value) {
                          <button
                            type="button"
                            class="px-3 py-1.5 rounded-full border text-xs cursor-pointer transition-colors"
                            [class]="
                              disruptionCategory() === reason.value
                                ? 'border-[var(--primary)] bg-[var(--primary)] text-[var(--on-primary)]'
                                : 'border-[var(--outline-variant)] bg-transparent text-[var(--on-surface)]'
                            "
                            [attr.aria-pressed]="disruptionCategory() === reason.value"
                            [attr.data-testid]="'disruption-' + reason.value"
                            (click)="toggleDisruption(reason.value)"
                          >
                            {{ reason.label }}
                          </button>
                        }
                      </div>
                    </fieldset>
                  }
                  <button
                    type="button"
                    class="btn-pill-action outline w-full"
                    [disabled]="submitting() || !canTriggerOverdueRevise()"
                    (click)="overdueRevise.emit({ roadmapId: selectedActiveRoadmapId(), disruptionCategory: disruptionCategory() })"
                    data-testid="adaptation-overdue-revise-btn"
                  >
                    <lucide-icon name="sparkles" [size]="13" class="text-[var(--sched-amber,var(--warning))]" aria-hidden="true"></lucide-icon>
                    <span>
                      Dời lịch hợp lý bằng AI (1 lượt AI)
                      @if (selectedRoadmapOverdueCount() > 0) {
                        &middot; {{ selectedRoadmapOverdueCount() }} quá hạn
                      }
                    </span>
                  </button>
                  @if (selectedRoadmapOverdueCount() === 0) {
                    <p class="text-[11px] text-[var(--on-surface-variant)]">
                      Lộ trình đang chọn không có nhiệm vụ quá hạn trong tuần này.
                    </p>
                  } @else {
                    <p class="text-[11px] text-[var(--sched-amber,var(--warning))]">
                      AI xem lý do và các buổi học gần đây để chọn cách học bù, hệ thống xếp vào giờ rảnh. Bạn xem Bản nháp rồi mới áp dụng.
                    </p>
                  }
                </div>
              </section>
            }
          </div>
        }

        <!-- Tab 2: Tạm dừng & Tiếp tục (Tự động điều chỉnh lịch) -->
        @if (activeTab() === 'pause') {
          <div class="space-y-4" role="tabpanel" aria-label="Tạm dừng và tiếp tục lộ trình">
            <!-- Paused Roadmaps: Resume with Automatic Schedule Adjustment -->
            @if (pausedRoadmaps().length > 0) {
              <div class="space-y-2.5">
                <div class="text-xs font-semibold text-[var(--warning)] flex items-center gap-1.5">
                  <lucide-icon name="pause-circle" [size]="14" aria-hidden="true"></lucide-icon>
                  <span>Lộ trình đang tạm dừng ({{ pausedRoadmaps().length }})</span>
                </div>

                @for (rm of pausedRoadmaps(); track rm.id) {
                  <div
                    class="p-3.5 rounded-lg border border-[var(--warning)]/35 bg-[var(--warning-soft)] space-y-2.5"
                    data-testid="paused-roadmap-card"
                  >
                    <div class="min-w-0">
                      <div class="text-xs font-semibold text-[var(--on-surface)] truncate">
                        {{ rm.title }}
                      </div>
                      @if (findPauseRecord(rm.id); as pauseRec) {
                        <div class="text-[11px] text-[var(--on-surface-variant)] ff-tabular mt-0.5">
                          {{ formatDate(pauseRec.pause_start_date) }} &rarr; {{ formatDate(pauseRec.pause_end_date) }}
                          @if (pauseRec.reason) {
                            &middot; {{ pauseRec.reason }}
                          }
                        </div>
                      }
                    </div>

                    <button
                      type="button"
                      class="btn-pill-action primary w-full"
                      [disabled]="submitting()"
                      (click)="onClickResume(rm.id)"
                      [attr.data-testid]="'resume-roadmap-btn-' + rm.id"
                    >
                      <lucide-icon name="play-circle" [size]="14" aria-hidden="true"></lucide-icon>
                      <span>Tiếp tục &amp; Tự động điều chỉnh lịch</span>
                    </button>
                    <p class="text-[10.5px] text-[var(--on-surface-variant)]">
                      Hệ thống tự động điều chỉnh các buổi học chưa hoàn thành từ hôm nay và không tính vào giới hạn dời lịch.
                    </p>
                  </div>
                }
              </div>
            }

            <!-- Pause Active Roadmap Form -->
            @if (activeRoadmaps().length > 0) {
              <div
                class="space-y-3"
                [class.pt-4]="pausedRoadmaps().length > 0"
                [class.border-t]="pausedRoadmaps().length > 0"
                [class.border-[var(--hairline)]]="pausedRoadmaps().length > 0"
              >
                <div class="text-xs font-semibold text-[var(--on-surface)]">
                  Tạm dừng lộ trình đang chọn
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div class="space-y-1">
                    <label for="pause-start-date" class="block text-[11px] font-medium text-[var(--on-surface-variant)]">
                      Ngày bắt đầu
                    </label>
                    <input
                      id="pause-start-date"
                      type="date"
                      [min]="todayIso()"
                      [ngModel]="pauseStartDate()"
                      (ngModelChange)="onPauseStartDateChange($event)"
                      class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-2.5 text-xs ff-tabular focus:outline-none focus:border-[var(--primary)]"
                    />
                  </div>
                  <div class="space-y-1">
                    <label for="pause-end-date" class="block text-[11px] font-medium text-[var(--on-surface-variant)]">
                      Dự kiến học lại
                    </label>
                    <input
                      id="pause-end-date"
                      type="date"
                      [min]="pauseStartDate() || todayIso()"
                      [ngModel]="pauseEndDate()"
                      (ngModelChange)="onPauseEndDateChange($event)"
                      class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-2.5 text-xs ff-tabular focus:outline-none focus:border-[var(--primary)]"
                    />
                  </div>
                </div>

                @if (pauseDateValidationError(); as dateErr) {
                  <p
                    role="alert"
                    aria-live="polite"
                    data-testid="pause-date-validation-error"
                    class="text-[11px] text-[var(--error)] flex items-start gap-1.5"
                  >
                    <lucide-icon name="alert-triangle" [size]="13" class="shrink-0 mt-0.5" aria-hidden="true"></lucide-icon>
                    <span>{{ dateErr }}</span>
                  </p>
                }

                <div class="space-y-1">
                  <label for="pause-reason" class="block text-[11px] font-medium text-[var(--on-surface-variant)]">
                    Lý do tạm dừng
                  </label>
                  <input
                    id="pause-reason"
                    type="text"
                    [ngModel]="pauseReason()"
                    (ngModelChange)="onPauseReasonChange($event)"
                    placeholder="Ví dụ: Đi công tác / thi cuối kỳ..."
                    class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface)] px-3 text-xs focus:outline-none focus:border-[var(--primary)]"
                  />
                </div>

                <button
                  type="button"
                  class="btn-pill-action outline w-full"
                  [disabled]="submitting() || !pauseRoadmapId() || !!pauseDateValidationError()"
                  (click)="onSubmitPause()"
                  data-testid="adaptation-pause-submit-btn"
                >
                  <lucide-icon name="pause-circle" [size]="13" aria-hidden="true"></lucide-icon>
                  <span>Tạm dừng lộ trình</span>
                </button>
              </div>
            } @else if (pausedRoadmaps().length === 0) {
              <p class="py-4 text-center text-xs text-[var(--on-surface-variant)]">
                Không có lộ trình đang hoạt động hoặc tạm dừng.
              </p>
            }
          </div>
        }

        <!-- Tab 3: Lịch sử điều chỉnh -->
        @if (activeTab() === 'history') {
          <section class="space-y-3" role="tabpanel" aria-label="Lịch sử điều chỉnh lịch">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-medium text-[var(--on-surface-variant)]">
                Các thay đổi gần đây
              </span>
              <button
                type="button"
                class="btn-pill-action ghost !min-h-7 !px-2 !py-1 text-xs"
                [disabled]="changesLoading()"
                (click)="refreshChanges.emit()"
                aria-label="Làm mới lịch sử điều chỉnh"
              >
                <lucide-icon name="refresh-cw" [size]="12" [class.animate-spin]="changesLoading()" aria-hidden="true"></lucide-icon>
                <span>Làm mới</span>
              </button>
            </div>

            @if (changesLoading() && changeLogs().length === 0) {
              <div class="py-6 text-center text-xs text-[var(--on-surface-variant)]">
                Đang tải lịch sử điều chỉnh...
              </div>
            } @else if (changeLogs().length === 0) {
              <div class="py-6 text-center text-xs text-[var(--on-surface-variant)]">
                Chưa có bản ghi điều chỉnh lịch nào.
              </div>
            } @else {
              <ol class="divide-y divide-[var(--hairline)] max-h-[380px] overflow-y-auto pr-1">
                @for (log of changeLogs(); track log.id) {
                  <li class="py-2.5 space-y-1 text-xs">
                    <div class="flex items-center justify-between gap-2">
                      <span class="font-medium text-[var(--on-surface)]">
                        {{ formatAction(log.action_type) }}
                      </span>
                      <span class="ff-tabular text-[10.5px] text-[var(--on-surface-variant)]">
                        {{ formatTimestamp(log.created_at) }}
                      </span>
                    </div>
                    <div class="text-[11px] text-[var(--on-surface-variant)] flex flex-wrap items-center gap-x-2 gap-y-0.5">
                      @if (log.roadmap_title) {
                        <span>{{ log.roadmap_title }}</span>
                        <span aria-hidden="true">&middot;</span>
                      }
                      <span class="ff-tabular">{{ log.affected_tasks_count }} nhiệm vụ</span>
                      @if (log.total_shifted_minutes > 0) {
                        <span aria-hidden="true">&middot;</span>
                        <span class="ff-tabular">{{ log.total_shifted_minutes }} phút</span>
                      }
                      @if (!log.counts_toward_budget) {
                        <span class="text-[var(--primary)] font-medium">
                          &middot; Không trừ ngân sách
                        </span>
                      }
                    </div>
                    @if (log.reason) {
                      <p class="text-[11px] text-[var(--on-surface-variant)] italic">
                        “{{ log.reason }}”
                      </p>
                    }
                  </li>
                }
              </ol>
            }
          </section>
        }
      </div>

      <ng-template #footer>
        <div class="w-full flex justify-end">
          <button
            type="button"
            class="btn-pill-action ghost"
            (click)="onDialogVisibleChange(false)"
            data-testid="adaptation-dialog-close-btn"
          >
            Đóng
          </button>
        </div>
      </ng-template>
    </p-dialog>
  `,
})
export class ScheduleAdaptationDialogComponent {
  readonly visible = input<boolean>(false);
  readonly activeRoadmaps = input<RoadmapResponse[]>([]);
  readonly pausedRoadmaps = input<RoadmapResponse[]>([]);
  readonly todayIncompleteCount = input<number>(0);
  readonly hasStalledTodayTasks = input<boolean>(false);
  readonly overdueRoadmapCounts = input<Record<string, number>>({});
  readonly changeLogs = input<ScheduleChangeLogItemResponse[]>([]);
  readonly activePauses = input<ActivePauseItemResponse[]>([]);
  readonly changesLoading = input<boolean>(false);
  readonly submitting = input<boolean>(false);
  readonly error = input<ScheduleApiError | null>(null);
  readonly userTimezone = input<string | null>(null);

  readonly visibleChange = output<boolean>();
  readonly batchBacklog = output<boolean>();
  readonly reoptimize = output<string>();
  readonly overdueRevise = output<OverdueRevisePayload>();
  readonly pauseRoadmap = output<PauseRoadmapSubmitPayload>();
  readonly resumeRoadmap = output<ResumeRoadmapSubmitPayload>();
  readonly refreshChanges = output<void>();
  readonly clearError = output<void>();

  readonly allowStalledBatch = signal<boolean>(false);

  readonly disruptionReasons: readonly { value: DisruptionCategory; label: string }[] = [
    { value: 'UNEXPECTED_BUSY', label: 'Bận đột xuất' },
    { value: 'HARDER_THAN_EXPECTED', label: 'Bài khó hơn dự kiến' },
    { value: 'LOW_ENERGY', label: 'Mệt, khó tập trung' },
  ];
  readonly disruptionCategory = signal<DisruptionCategory | null>(null);

  readonly selectedActiveRoadmapId = linkedSignal<RoadmapResponse[], string>({
    source: this.activeRoadmaps,
    computation: (list, prev) => {
      if (prev && list.some((r) => r.id === prev.value)) {
        return prev.value;
      }
      return list[0]?.id ?? '';
    },
  });

  readonly pauseRoadmapId = linkedSignal<RoadmapResponse[], string>({
    source: this.activeRoadmaps,
    computation: (list, prev) => {
      if (prev && list.some((r) => r.id === prev.value)) {
        return prev.value;
      }
      return list[0]?.id ?? '';
    },
  });

  readonly selectedActiveRoadmap = computed<RoadmapResponse | null>(() => {
    const id = this.selectedActiveRoadmapId();
    return this.activeRoadmaps().find((r) => r.id === id) ?? null;
  });

  readonly activeTab = linkedSignal<
    { visible: boolean; pausedCount: number },
    AdaptationTab
  >({
    source: () => ({ visible: this.visible(), pausedCount: this.pausedRoadmaps().length }),
    computation: (src, prev) => {
      if (!src.visible) {
        return prev?.value ?? (src.pausedCount > 0 ? 'pause' : 'optimize');
      }
      if (!prev || prev.source.visible !== src.visible || (prev.source.pausedCount === 0 && src.pausedCount > 0)) {
        return src.pausedCount > 0 ? 'pause' : 'optimize';
      }
      return prev.value;
    },
  });

  readonly todayIso = computed<string>(() => {
    this.visible();
    return formatIsoDateInTimeZone(new Date(), this.userTimezone());
  });
  readonly pauseStartDate = linkedSignal<string, string>({
    source: this.todayIso,
    computation: (today) => today,
  });
  readonly pauseEndDate = linkedSignal<string, string>({
    source: this.todayIso,
    computation: (today) => addDaysToIsoDateUtc(today, 7),
  });
  readonly pauseReason = signal<string>('');

  readonly pendingDominoAction = linkedSignal<boolean, PendingDominoAction | null>({
    source: this.visible,
    computation: (isVisible, prev) => (isVisible ? (prev?.value ?? null) : null),
  });

  readonly softOverflowConfirmed = linkedSignal<
    { visible: boolean; error: ScheduleApiError | null },
    boolean
  >({
    source: () => ({ visible: this.visible(), error: this.error() }),
    computation: () => false,
  });

  readonly isSoftOverflowError = computed<boolean>(
    () => this.error()?.code === 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED'
  );

  readonly showSoftOverflowPanel = computed<boolean>(
    () => this.isSoftOverflowError() && this.pendingDominoAction() !== null
  );

  readonly softOverflowWarnings = computed<SoftOverflowWarningSchema[]>(() => {
    const err = this.error();
    if (err?.code !== 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED') {
      return [];
    }
    return err.softOverflowWarnings ?? [];
  });

  readonly pauseDateValidationError = computed<string | null>(() => {
    const start = this.pauseStartDate().trim();
    const end = this.pauseEndDate().trim();
    const today = this.todayIso();

    if (start && start < today) {
      return 'Ngày bắt đầu tạm dừng phải từ hôm nay trở đi.';
    }
    if (start && end && end < start) {
      return 'Ngày dự kiến học lại không được sớm hơn ngày bắt đầu tạm dừng.';
    }
    return null;
  });

  readonly selectedRoadmapOverdueCount = computed<number>(() => {
    const id = this.selectedActiveRoadmapId();
    if (!id) return 0;
    return this.overdueRoadmapCounts()[id] ?? 0;
  });

  readonly canTriggerOverdueRevise = computed<boolean>(() => {
    return Boolean(this.selectedActiveRoadmapId()) && this.selectedRoadmapOverdueCount() > 0;
  });

  toggleDisruption(value: DisruptionCategory): void {
    this.disruptionCategory.update((current) => (current === value ? null : value));
  }

  getOverdueCount(roadmapId: string): number {
    return this.overdueRoadmapCounts()[roadmapId] ?? 0;
  }

  getAccent(roadmapId: string): string {
    return getRoadmapAccent(roadmapId).dotColor;
  }

  getBudgetPercent(rm: RoadmapResponse): number {
    if (!rm.weekly_reschedule_budget || rm.weekly_reschedule_budget <= 0) return 0;
    return Math.min(100, Math.round((rm.weekly_reschedule_used / rm.weekly_reschedule_budget) * 100));
  }

  findPauseRecord(roadmapId: string): ActivePauseItemResponse | undefined {
    return this.activePauses().find((p) => p.roadmap_id === roadmapId);
  }

  formatDate(isoDate: string): string {
    return formatFullDateVi(isoDate);
  }

  formatAction(actionType: string): string {
    return formatChangeActionVi(actionType);
  }

  formatTimestamp(iso: string): string {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  }

  onDialogVisibleChange(nextVisible: boolean): void {
    if (!nextVisible) {
      this.resetSoftOverflowConfirmationState();
    }
    this.visibleChange.emit(nextVisible);
  }

  onSelectedRoadmapChange(roadmapId: string): void {
    this.selectedActiveRoadmapId.set(roadmapId);
    this.pauseRoadmapId.set(roadmapId);
    this.resetSoftOverflowConfirmationState();
  }

  onPauseRoadmapChange(roadmapId: string): void {
    this.onSelectedRoadmapChange(roadmapId);
  }

  onPauseStartDateChange(value: string): void {
    this.pauseStartDate.set(value);
    this.resetSoftOverflowConfirmationState();
  }

  onPauseEndDateChange(value: string): void {
    this.pauseEndDate.set(value);
    this.resetSoftOverflowConfirmationState();
  }

  onPauseReasonChange(value: string): void {
    this.pauseReason.set(value);
    this.resetSoftOverflowConfirmationState();
  }

  onClickResume(roadmapId: string): void {
    if (!roadmapId || this.submitting()) return;
    this.softOverflowConfirmed.set(false);
    this.pendingDominoAction.set({ kind: 'resume', roadmapId });
    this.resumeRoadmap.emit({
      roadmapId,
      request: { confirm_soft_overflow: false },
    });
  }

  onSubmitPause(): void {
    const id = this.pauseRoadmapId();
    if (!id || this.submitting() || this.pauseDateValidationError()) return;

    const request: PauseRoadmapRequest = {
      pause_start_date: this.pauseStartDate() || null,
      pause_end_date: this.pauseEndDate() || null,
      reason: this.pauseReason().trim() || null,
      confirm_soft_overflow: false,
    };

    this.softOverflowConfirmed.set(false);
    this.pendingDominoAction.set({ kind: 'pause', roadmapId: id, request });
    this.pauseRoadmap.emit({ roadmapId: id, request });
  }

  onConfirmSoftOverflow(): void {
    const pending = this.pendingDominoAction();
    if (!pending || !this.softOverflowConfirmed() || this.submitting()) return;

    if (pending.kind === 'pause') {
      const confirmedRequest: PauseRoadmapRequest = {
        ...pending.request,
        confirm_soft_overflow: true,
      };
      this.pauseRoadmap.emit({
        roadmapId: pending.roadmapId,
        request: confirmedRequest,
      });
      return;
    }

    this.resumeRoadmap.emit({
      roadmapId: pending.roadmapId,
      request: { confirm_soft_overflow: true },
    });
  }

  private resetSoftOverflowConfirmationState(): void {
    const hadSoftOverflowError = this.isSoftOverflowError();
    this.softOverflowConfirmed.set(false);
    this.pendingDominoAction.set(null);
    if (hadSoftOverflowError) {
      this.clearError.emit();
    }
  }
}
