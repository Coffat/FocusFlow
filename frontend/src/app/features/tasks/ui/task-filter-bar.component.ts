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
} from '../models/task.model';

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
  styles: `
    input[type='search']::-webkit-search-cancel-button {
      display: none;
    }
  `,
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
  template: `
    <section
      aria-label="Bộ lọc và tìm kiếm nhiệm vụ"
      class="border-b border-[var(--outline-variant)] bg-[var(--surface-container-lowest)]"
    >
      <!-- Top Row: Search + Inline Selects -->
      <div class="flex flex-col gap-2 px-4 pt-3 pb-2.5 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
        <!-- Search input -->
        <div class="relative flex-1 min-w-0">
          <label for="task-search-input" class="sr-only">Tìm kiếm nhiệm vụ</label>
          <span
            class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 inline-flex items-center justify-center text-[var(--on-surface-variant)]"
            aria-hidden="true"
          >
            <lucide-icon name="search" [size]="16" aria-hidden="true"></lucide-icon>
          </span>
          <input
            #searchField
            id="task-search-input"
            type="search"
            data-testid="task-search-input"
            [value]="searchQuery()"
            (input)="searchChange.emit(searchField.value)"
            placeholder="Tìm nhiệm vụ, kỹ năng, tài liệu"
            class="h-9 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-low)] pl-9 pr-9 text-xs text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] hover:border-[var(--outline)] focus:border-[var(--primary)] focus:bg-[var(--surface-container-lowest)] focus:outline-none focus:ring-2 focus:ring-[var(--primary-soft)] transition-colors sm:text-[13px]"
          />
          @if (searchQuery()) {
            <button
              type="button"
              data-testid="clear-search-btn"
              (click)="searchChange.emit(''); searchField.focus()"
              aria-label="Xóa từ khóa tìm kiếm"
              class="absolute right-1.5 top-1/2 grid size-6 -translate-y-1/2 place-items-center rounded-md bg-[var(--surface-container-high)] text-[var(--on-surface)] hover:bg-[var(--surface-container-highest)] focus-visible:outline focus-visible:outline-[var(--primary)] cursor-pointer"
            >
              <lucide-icon name="x" [size]="14" aria-hidden="true"></lucide-icon>
            </button>
          }
        </div>

        <div class="grid min-w-0 grid-cols-2 gap-2 sm:w-80 sm:shrink-0">
          <p-select
            inputId="roadmap-filter-select"
            data-testid="roadmap-filter-select"
            ariaLabel="Lọc theo lộ trình"
            [options]="roadmapOptions()"
            optionValue="value"
            optionLabel="label"
            [ngModel]="selectedRoadmapId()"
            (ngModelChange)="roadmapChange.emit($event)"
            appendTo="body"
            styleClass="ff-task-filter-select"
            panelStyleClass="ff-task-filter-options"
            [checkmark]="true"
            [selectOnFocus]="false"
          />
          <p-select
            inputId="milestone-filter-select"
            data-testid="milestone-filter-select"
            ariaLabel="Lọc theo cột mốc"
            [disabled]="!selectedRoadmapId() || milestones().length === 0"
            [options]="milestoneOptions()"
            optionValue="value"
            optionLabel="label"
            [ngModel]="selectedMilestoneId()"
            (ngModelChange)="milestoneChange.emit($event)"
            appendTo="body"
            styleClass="ff-task-filter-select"
            panelStyleClass="ff-task-filter-options"
            [checkmark]="true"
            [selectOnFocus]="false"
          />
        </div>
      </div>

      <!-- Bottom Row: Clean Underline Tabs (No chunky pills) -->
      <div class="flex flex-wrap items-center justify-between gap-2 px-4">
        <div
          class="flex flex-wrap items-center gap-x-2 gap-y-0.5 min-w-0"
          role="tablist"
          aria-label="Lọc nhanh theo trạng thái nhiệm vụ"
        >
          @for (tab of tabs; track tab.key) {
            <button
              type="button"
              role="tab"
              [attr.aria-selected]="activeTab() === tab.key"
              [attr.data-testid]="'tab-' + tab.key"
              (click)="tabChange.emit(tab.key)"
              class="inline-flex items-center gap-1.5 rounded-t-md border-b-2 px-2 py-2.5 text-xs transition-colors cursor-pointer whitespace-nowrap focus-visible:outline focus-visible:-outline-offset-2 focus-visible:outline-[var(--primary)]"
              [class]="tabButtonClass(tab)"
            >
              @if (tab.key === 'overdue' && tabCounts().overdue > 0) {
                <span
                  class="w-1.5 h-1.5 rounded-full bg-[var(--warning)] shrink-0"
                  aria-hidden="true"
                ></span>
              }
              <span>{{ tab.label }}</span>
              <span
                class="ff-tabular text-[11px]"
                [class]="
                  activeTab() === tab.key
                    ? 'text-[var(--on-surface)] font-semibold'
                    : 'text-[var(--on-surface-variant)]/75'
                "
              >
                {{ tabCounts()[tab.key] }}
              </span>
            </button>
          }
        </div>

        <span class="sr-only" data-testid="total-count-label">
          Tổng: {{ totalCount() }}
        </span>
      </div>
    </section>
  `,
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
