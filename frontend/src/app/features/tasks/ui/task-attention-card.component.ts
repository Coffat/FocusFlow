import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TaskAttentionSummary, TaskFilterTab } from '../models/task.model';

@Component({
  selector: 'ff-task-attention-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'block min-w-0 w-full' },
  imports: [],
  template: `
    <section
      aria-label="Cần chú ý và ngân sách dời lịch tuần"
      data-testid="task-attention-card"
    >
      <!-- Sleek 1-line inline overdue recovery strip per roadmap (UC-23, BUSR-06 & BUSR-02) -->
      @for (rm of summary().roadmapsWithOverdue; track rm.roadmapId) {
        <div
          class="flex flex-wrap items-center justify-between gap-2 px-4 py-2 bg-[var(--warning-soft)]/50 border-b border-[var(--outline-variant)] text-xs"
        >
          <div class="flex items-center gap-2 min-w-0">
            <span
              class="w-1.5 h-1.5 rounded-full bg-[var(--warning)] shrink-0"
              aria-hidden="true"
            ></span>
            <span class="text-[var(--on-surface)] truncate">
              <strong class="ff-tabular font-semibold">{{ rm.overdueCount }}</strong>
              nhiệm vụ quá hạn ở
              <strong class="font-medium">{{ rm.roadmapTitle }}</strong>
            </span>
          </div>

          <button
            type="button"
            data-testid="ai-overdue-recovery-btn"
            [disabled]="recoveringRoadmapId() === rm.roadmapId"
            (click)="triggerRecovery.emit(rm.roadmapId)"
            class="shrink-0 font-medium text-[var(--warning)] hover:underline disabled:opacity-60 cursor-pointer transition-opacity"
          >
            {{
              recoveringRoadmapId() === rm.roadmapId
                ? 'Đang khởi tạo bản nháp AI...'
                : 'Dời lịch hợp lý bằng AI →'
            }}
          </button>
        </div>
      }

      <!-- Compact 1-line attention counters & weekly reschedule budget bar -->
      @if (
        summary().overdueCount > 0 ||
        summary().stalledCount > 0 ||
        summary().blockedCount > 0 ||
        summary().activeBudgetRoadmaps.length > 0
      ) {
        <div
          class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 px-4 py-1.5 bg-[var(--surface-container-low)]/40 border-b border-[var(--outline-variant)] text-[11px] text-[var(--on-surface-variant)]"
        >
          <div class="flex flex-wrap items-center gap-3">
            <button
              type="button"
              data-testid="attention-overdue-btn"
              (click)="quickFilter.emit('overdue')"
              class="inline-flex items-center gap-1 hover:text-[var(--on-surface)] cursor-pointer transition-colors"
              [class.text-[var(--error)]]="summary().overdueCount > 0"
              [class.font-medium]="summary().overdueCount > 0"
            >
              <span>Quá hạn</span>
              <span class="ff-tabular">{{ summary().overdueCount }}</span>
            </button>

            <span aria-hidden="true" class="text-[var(--outline-variant)]">&middot;</span>

            <button
              type="button"
              data-testid="attention-stalled-btn"
              (click)="quickFilter.emit('stalled')"
              class="inline-flex items-center gap-1 hover:text-[var(--on-surface)] cursor-pointer transition-colors"
              [class.text-[var(--intelligence)]]="summary().stalledCount > 0"
              [class.font-medium]="summary().stalledCount > 0"
            >
              <span>Đình trệ</span>
              <span class="ff-tabular">{{ summary().stalledCount }}</span>
            </button>

            <span aria-hidden="true" class="text-[var(--outline-variant)]">&middot;</span>

            <button
              type="button"
              data-testid="attention-blocked-btn"
              (click)="quickFilter.emit('blocked')"
              class="inline-flex items-center gap-1 hover:text-[var(--on-surface)] cursor-pointer transition-colors"
              [class.text-[var(--warning)]]="summary().blockedCount > 0"
              [class.font-medium]="summary().blockedCount > 0"
            >
              <span>Bị chặn</span>
              <span class="ff-tabular">{{ summary().blockedCount }}</span>
            </button>
          </div>

          @if (summary().activeBudgetRoadmaps.length > 0) {
            <div class="flex flex-wrap items-center gap-3">
              @for (rm of summary().activeBudgetRoadmaps; track rm.roadmapId) {
                <div class="inline-flex items-center gap-1.5" data-testid="budget-roadmap-item">
                  @if (rm.weeklyBudget !== null && rm.weeklyUsed !== null && rm.weeklyRemaining !== null && rm.budgetPct !== null) {
                    <span class="truncate max-w-[10rem]" [title]="rm.roadmapTitle">
                      Dời lịch tuần ({{ rm.roadmapTitle }}):
                    </span>
                    <span
                      class="h-1 w-10 overflow-hidden rounded-full bg-[var(--surface-container-high)]"
                      role="progressbar"
                      [attr.aria-label]="'Ngân sách dời lịch tuần của ' + rm.roadmapTitle"
                      [attr.aria-valuenow]="rm.weeklyUsed"
                      [attr.aria-valuemin]="0"
                      [attr.aria-valuemax]="rm.weeklyBudget"
                    >
                      <span
                        class="block h-full transition-all duration-200"
                        [style.width.%]="rm.budgetPct"
                        [style.background-color]="
                          rm.weeklyRemaining === 0
                            ? 'var(--error)'
                            : rm.budgetPct >= 66
                              ? 'var(--warning)'
                              : 'var(--primary)'
                        "
                      ></span>
                    </span>
                    <span
                      class="ff-tabular font-semibold"
                      [class]="
                        rm.weeklyRemaining === 0
                          ? 'text-[var(--error)]'
                          : rm.budgetPct >= 66
                            ? 'text-[var(--warning)]'
                            : 'text-[var(--on-surface)]'
                      "
                    >{{ rm.weeklyUsed }}/{{ rm.weeklyBudget }}</span>
                  }
                </div>
              }
            </div>
          }
        </div>
      }
    </section>
  `,
})
export class TaskAttentionCardComponent {
  readonly summary = input.required<TaskAttentionSummary>();
  readonly recoveringRoadmapId = input<string | null>(null);

  readonly quickFilter = output<TaskFilterTab>();
  readonly triggerRecovery = output<string>();
}
