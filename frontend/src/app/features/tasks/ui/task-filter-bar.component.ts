import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  ChevronDown,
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
  imports: [FormsModule, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        ChevronDown,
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
            class="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--on-surface-variant)]"
            aria-hidden="true"
          >
            <lucide-icon name="search" [size]="14"></lucide-icon>
          </span>
          <input
            id="task-search-input"
            type="search"
            data-testid="task-search-input"
            [ngModel]="searchQuery()"
            (ngModelChange)="searchChange.emit($event)"
            placeholder="Tìm nhiệm vụ, kỹ năng, tài liệu"
            class="w-full h-8 pl-8 pr-7 rounded-lg bg-transparent text-xs sm:text-[13px] text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)]/75 focus:outline-none focus:bg-[var(--surface-container-low)]/60 transition-colors"
          />
          @if (searchQuery().trim().length > 0) {
            <button
              type="button"
              data-testid="clear-search-btn"
              (click)="searchChange.emit('')"
              aria-label="Xóa từ khóa tìm kiếm"
              class="absolute right-1.5 top-1/2 -translate-y-1/2 p-1 rounded-md text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] hover:bg-[var(--surface-container-low)] cursor-pointer"
            >
              <lucide-icon name="x" [size]="12" aria-hidden="true"></lucide-icon>
            </button>
          }
        </div>

        <!-- Compact Inline Selects -->
        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <div class="relative min-w-0 max-w-[11rem]">
            <label for="roadmap-filter-select" class="sr-only">Lọc theo lộ trình</label>
            <select
              id="roadmap-filter-select"
              data-testid="roadmap-filter-select"
              [ngModel]="selectedRoadmapId()"
              (ngModelChange)="roadmapChange.emit($event)"
              style="background-image: none;"
              class="w-full h-8 appearance-none rounded-lg border border-transparent hover:border-[var(--outline-variant)] bg-transparent hover:bg-[var(--surface-container-low)]/60 pl-2.5 pr-7 text-xs font-medium text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)] cursor-pointer transition-colors"
            >
              <option value="">Tất cả lộ trình</option>
              @for (rm of roadmaps(); track rm.id) {
                <option [value]="rm.id">{{ rm.title }}</option>
              }
            </select>
            <lucide-icon
              name="chevron-down"
              [size]="12"
              aria-hidden="true"
              class="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[var(--on-surface-variant)]"
            ></lucide-icon>
          </div>

          <div class="relative min-w-0 max-w-[10.5rem]">
            <label for="milestone-filter-select" class="sr-only">Lọc theo cột mốc</label>
            <select
              id="milestone-filter-select"
              data-testid="milestone-filter-select"
              [disabled]="!selectedRoadmapId() || milestones().length === 0"
              [ngModel]="selectedMilestoneId()"
              (ngModelChange)="milestoneChange.emit($event)"
              style="background-image: none;"
              class="w-full h-8 appearance-none rounded-lg border border-transparent hover:border-[var(--outline-variant)] bg-transparent hover:bg-[var(--surface-container-low)]/60 pl-2.5 pr-7 text-xs font-medium text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] disabled:opacity-45 disabled:cursor-not-allowed disabled:hover:border-transparent disabled:hover:bg-transparent focus:outline-none focus:border-[var(--primary)] cursor-pointer transition-colors"
            >
              <option value="">Tất cả cột mốc</option>
              @for (ms of milestones(); track ms.id) {
                <option [value]="ms.id">{{ ms.sequence_order }}. {{ ms.title }}</option>
              }
            </select>
            <lucide-icon
              name="chevron-down"
              [size]="12"
              aria-hidden="true"
              class="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[var(--on-surface-variant)]"
            ></lucide-icon>
          </div>
        </div>
      </div>

      <!-- Bottom Row: Clean Underline Tabs (No chunky pills) -->
      <div class="flex flex-wrap items-center justify-between gap-2 px-4">
        <div
          class="flex flex-wrap items-center gap-x-4 gap-y-0.5 min-w-0"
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
              class="relative inline-flex items-center gap-1.5 py-2.5 text-xs border-b-2 transition-colors cursor-pointer whitespace-nowrap focus:outline-none focus-visible:text-[var(--primary)]"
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

        <div class="flex items-center gap-2 shrink-0 pl-2">
          <span class="sr-only" data-testid="total-count-label">
            Tổng: {{ totalCount() }}
          </span>
          @if (hasActiveFilter()) {
            <button
              type="button"
              data-testid="clear-filters-btn"
              (click)="clearAll.emit()"
              class="inline-flex items-center gap-1 py-1 px-1.5 rounded text-[11px] font-medium text-[var(--primary)] hover:underline cursor-pointer whitespace-nowrap"
            >
              <lucide-icon name="x" [size]="11" aria-hidden="true"></lucide-icon>
              <span>Đặt lại</span>
            </button>
          }
        </div>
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
  readonly clearAll = output<void>();

  protected readonly tabs = FILTER_TABS;

  protected readonly hasActiveFilter = computed(
    () =>
      this.activeTab() !== 'all' ||
      Boolean(this.selectedRoadmapId()) ||
      Boolean(this.selectedMilestoneId()) ||
      this.searchQuery().trim().length > 0
  );

  protected tabButtonClass(tab: FilterTabDef): string {
    const isActive = this.activeTab() === tab.key;
    if (isActive) {
      return 'border-[var(--primary)] text-[var(--on-surface)] font-semibold';
    }
    return 'border-transparent text-[var(--on-surface-variant)] hover:text-[var(--on-surface)] font-normal';
  }
}
