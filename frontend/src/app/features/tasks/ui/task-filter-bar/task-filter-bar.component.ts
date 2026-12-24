import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Select } from 'primeng/select';
import {
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Search,
  X,
} from 'lucide-angular';
import {
  MilestoneResponse,
  RoadmapResponse,
  TaskFilterTab,
  TaskTabCounts,
} from '../../models/task.model';

interface FilterTabDef {
  key: TaskFilterTab;
  label: string;
  tone: 'default' | 'error' | 'intelligence' | 'warning' | 'primary';
}

const FILTER_TABS: readonly FilterTabDef[] = [
  { key: 'all', label: 'Tất cả', tone: 'default' },
  { key: 'overdue', label: 'Quá hạn', tone: 'error' },
  { key: 'stalled', label: 'Đình trệ', tone: 'intelligence' },
  { key: 'blocked', label: 'Bị chặn', tone: 'warning' },
  { key: 'backlog', label: 'Chưa xếp lịch', tone: 'primary' },
  { key: 'scheduled', label: 'Đã lên lịch', tone: 'default' },
  { key: 'completed', label: 'Hoàn thành', tone: 'primary' },
];

@Component({
  selector: 'ff-task-filter-bar',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'block min-w-0 w-full' },
  imports: [FormsModule, LucideAngularModule, Select],
  styleUrl: './task-filter-bar.component.scss',
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Search,
        X,
      }),
    },
  ],
  templateUrl: './task-filter-bar.component.html',
})
export class TaskFilterBarComponent {
  readonly activeTab = input.required<TaskFilterTab>();
  readonly tabCounts = input.required<TaskTabCounts>();
  readonly roadmaps = input.required<RoadmapResponse[]>();
  readonly milestones = input<MilestoneResponse[]>([]);
  readonly selectedRoadmapId = input<string>('');
  readonly selectedMilestoneId = input<string>('');
  readonly searchQuery = input<string>('');
  readonly totalCount = input<number>(0);

  readonly tabChange = output<TaskFilterTab>();
  readonly roadmapChange = output<string>();
  readonly milestoneChange = output<string>();
  readonly searchChange = output<string>();

  protected readonly tabs = FILTER_TABS;
  protected readonly roadmapOptions = computed(() => [
    { value: '', label: 'Tất cả lộ trình' },
    ...this.roadmaps().map((roadmap) => ({ value: roadmap.id, label: roadmap.title })),
  ]);
  protected readonly milestoneOptions = computed(() => [
    { value: '', label: 'Tất cả cột mốc' },
    ...this.milestones().map((milestone) => ({
      value: milestone.id,
      label: `${milestone.sequence_order}. ${milestone.title}`,
    })),
  ]);

  protected tabButtonClass(tab: FilterTabDef): string {
    const isActive = this.activeTab() === tab.key;
    if (isActive) {
      return 'border-[var(--primary)] bg-[var(--primary-soft)] text-[var(--primary)] font-semibold';
    }
    return 'border-transparent text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] hover:text-[var(--on-surface)] font-medium';
  }
}
