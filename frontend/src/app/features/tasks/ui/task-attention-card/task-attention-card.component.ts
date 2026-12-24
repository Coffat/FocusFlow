import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RoadmapRescheduleBudget } from '../../models/task.model';

@Component({
  selector: 'ff-task-attention-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'block min-w-0 w-full' },
  templateUrl: './task-attention-card.component.html',
})
export class TaskAttentionCardComponent {
  readonly budgets = input.required<RoadmapRescheduleBudget[]>();
}
