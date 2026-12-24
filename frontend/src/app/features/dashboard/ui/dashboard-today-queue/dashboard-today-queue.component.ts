import { Component, ChangeDetectionStrategy, input, computed } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  Focus,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Play,
  Timer,
} from 'lucide-angular';
import { DashboardTodayQueueItem } from '../../models/dashboard.model';

@Component({
  selector: 'app-dashboard-today-queue',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LucideAngularModule],
  styleUrl: './dashboard-today-queue.component.scss',
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ Focus, Play, Timer })
    }
  ],
  templateUrl: './dashboard-today-queue.component.html'
})
export class DashboardTodayQueueComponent {
  readonly tasks = input<DashboardTodayQueueItem[]>([]);
  readonly preview = input(false);

  readonly previewTasks = computed(() => {
    const remaining = this.tasks().filter(task => task.status !== 'completed');
    const next = remaining.find(task => task.status === 'in_progress')
      ?? remaining.find(task => task.status === 'active')
      ?? remaining[0];

    return next ? [next, ...remaining.filter(task => task.id !== next.id).slice(0, 2)] : [];
  });

  readonly activeTask = computed(() => {
    return this.tasks().find(t => t.status === 'active') || this.tasks()[0];
  });

  readonly upcomingTasks = computed(() => {
    const active = this.activeTask();
    return this.tasks().filter(t => t.id !== active?.id);
  });
}
