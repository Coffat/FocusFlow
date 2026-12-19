import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RoadmapRescheduleBudget } from '../models/task.model';

@Component({
  selector: 'ff-task-attention-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'block min-w-0 w-full' },
  template: `
    <section
      aria-label="Lượt dời lịch tuần"
      data-testid="task-attention-card"
    >
      @if (budgets().length > 0) {
        <div
          class="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2 border-b border-[var(--outline-variant)] text-xs text-[var(--on-surface-variant)]"
        >
          <span class="font-medium text-[var(--on-surface)]">Lượt dời lịch tuần</span>
          <div class="flex flex-wrap items-center gap-3">
            @for (rm of budgets(); track rm.roadmapId) {
              <div class="inline-flex items-center gap-2 rounded-lg bg-[var(--surface-container-low)] px-2 py-1" data-testid="budget-roadmap-item">
                <span class="truncate max-w-[10rem]" [title]="rm.roadmapTitle">
                  {{ rm.roadmapTitle }}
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
              </div>
            }
          </div>
        </div>
      }
    </section>
  `,
})
export class TaskAttentionCardComponent {
  readonly budgets = input.required<RoadmapRescheduleBudget[]>();
}
