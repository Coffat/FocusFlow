import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  AlertTriangle,
  CheckCircle2,
  GitBranch,
  LUCIDE_ICONS,
  Link2,
  Lock,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  X,
} from 'lucide-angular';
import {
  ResolvedPredecessorTask,
  TaskApiError,
  TaskResponse,
  formatTaskSchedule,
  isTaskStalled,
} from '../models/task.model';
import { TaskResourceListComponent } from '../../../shared/components/task-resource-list/task-resource-list.component';
import { normalizeTaskResources } from '../../../shared/components/task-resource-list/task-resource.utils';

@Component({
  selector: 'ff-task-inspector-panel',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        CheckCircle2,
        GitBranch,
        Link2,
        Lock,
        Plus,
        X,
      }),
    },
  ],
  template: `
    <section
      aria-label="Chi tiết nhiệm vụ và điều kiện tiên quyết"
      data-testid="task-inspector-panel"
      class="space-y-5"
    >
      @if (task(); as current) {
        <div class="space-y-2">
          <h2 class="m-0 font-serif text-2xl font-medium leading-tight break-words text-[var(--on-surface)]">
            {{ current.title }}
          </h2>
          @if (eyebrowPath()) {
            <p class="m-0 text-sm break-words text-[var(--on-surface-variant)]">{{ eyebrowPath() }}</p>
          }
        </div>

        <div aria-label="Trạng thái và lịch học" class="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-[var(--hairline-subtle)] pb-4 text-xs text-[var(--on-surface-variant)]">
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1 font-medium">
              <span class="inline-flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full shrink-0" [class]="statusDotClass()" aria-hidden="true"></span>
                {{ statusLabel() }}
              </span>
              @if (current.is_overdue && current.status !== 'COMPLETED') {
                <span class="text-[var(--error)] font-semibold">Quá hạn</span>
              }
              @if (stalled() && current.status !== 'COMPLETED') {
                <span class="text-[var(--intelligence)] font-semibold">Đình trệ</span>
              }
              @if (current.is_blocked && current.status !== 'COMPLETED') {
                <span class="text-[var(--warning)] font-semibold">Bị chặn</span>
              }
            </div>
            @if (current.scheduled_date) {
              <span class="tabular-nums">{{ scheduleText() }}</span>
            }
            <span class="tabular-nums">{{ current.estimated_minutes }} phút</span>
            @if (current.reschedule_count > 0) {
              <span>Đã dời {{ current.reschedule_count }} lần</span>
            }
            @if ((current.out_degree ?? 0) > 0) {
              <span>Mở khóa {{ current.out_degree }} nhiệm vụ</span>
            }
        </div>

        <!-- Description, Outcomes & Completion Criteria -->
        @if (current.description || (current.learning_outcomes?.length ?? 0) > 0 || current.completion_criteria) {
          <div class="space-y-3">
            @if (current.description) {
              <div class="space-y-1.5">
                <p class="text-xs sm:text-[13px] text-[var(--on-surface-variant)] leading-relaxed whitespace-pre-line break-words">
                  {{ current.description }}
                </p>
              </div>
            }

            @if ((current.learning_outcomes?.length ?? 0) > 0) {
              <div class="space-y-1.5">
                <h3 class="text-sm font-semibold text-[var(--on-surface)]">
                  Kết quả cần đạt
                </h3>
                <ul class="space-y-1 pl-4 list-disc text-xs sm:text-[13px] text-[var(--on-surface-variant)]">
                  @for (outcome of current.learning_outcomes ?? []; track $index) {
                    <li class="leading-relaxed">{{ outcome }}</li>
                  }
                </ul>
              </div>
            }

            @if (current.completion_criteria) {
              <div class="space-y-1 rounded-lg bg-[var(--primary-soft)] px-3.5 py-3">
                <h3 class="text-sm font-semibold text-[var(--on-surface)]">
                  Tiêu chí hoàn thành
                </h3>
                <p class="text-xs sm:text-[13px] text-[var(--on-surface-variant)] leading-relaxed whitespace-pre-line break-words">
                  {{ current.completion_criteria }}
                </p>
              </div>
            }
          </div>
        }

        <!-- Learning Resources -->
        @if (hasResources()) {
          <div
            class="pt-4 border-t border-[var(--hairline-subtle)]"
            data-testid="inspector-task-resources"
          >
            <ff-task-resource-list
              [resources]="current.learning_resources"
              mode="list"
              heading="Tài liệu học tập"
            />
          </div>
        }

        <!-- Prerequisite Dependency Manager -->
        <div
          [hidden]="!resolvedPredecessors().length && !dependencyError() && !predecessorCandidates().length"
          class="space-y-3 border-t border-[var(--hairline-subtle)] pt-4"
          data-testid="dag-dependency-section"
        >
          @if (resolvedPredecessors().length > 0) {
            <div class="flex items-center justify-between gap-2">
              <h3 class="text-sm font-semibold text-[var(--on-surface)] flex items-center gap-1.5">
                <lucide-icon name="git-branch" [size]="13" aria-hidden="true"></lucide-icon>
                <span>Nhiệm vụ cần hoàn thành trước</span>
              </h3>
              <span class="ff-tabular text-[11px] text-[var(--on-surface-variant)]">
                {{ resolvedPredecessors().length }} tiền đề
              </span>
            </div>
          }

          @if (dependencyError(); as depErr) {
            <div
              role="alert"
              data-testid="dependency-error-alert"
              class="p-2.5 rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] text-xs text-[var(--error)] space-y-1"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="font-semibold flex items-center gap-1">
                  <lucide-icon name="alert-triangle" [size]="12" aria-hidden="true"></lucide-icon>
                  <span>{{ depErr.code === 'DEPENDENCY_CYCLE_DETECTED' ? 'Phát hiện vòng lặp thứ tự học' : 'Không thể cập nhật điều kiện tiên quyết' }}</span>
                </span>
                <button
                  type="button"
                  (click)="dismissDependencyError.emit()"
                  aria-label="Đóng thông báo lỗi điều kiện tiên quyết"
                  class="p-0.5 hover:opacity-80 cursor-pointer"
                >
                  <lucide-icon name="x" [size]="12" aria-hidden="true"></lucide-icon>
                </button>
              </div>
              <p class="leading-snug text-[var(--on-surface)]">{{ depErr.message }}</p>
            </div>
          }

          @if (resolvedPredecessors().length > 0) {
            <ul class="divide-y divide-[var(--hairline-subtle)] rounded-lg border border-[var(--outline-variant)]" data-testid="predecessor-list">
              @for (pred of resolvedPredecessors(); track pred.id) {
                <li class="flex items-center justify-between gap-2 px-3 py-2">
                  <button
                    type="button"
                    data-testid="predecessor-jump-btn"
                    [disabled]="!pred.isKnown"
                    (click)="selectPredecessor.emit(pred.id)"
                    class="min-w-0 flex-1 text-left space-y-0.5 cursor-pointer disabled:cursor-default"
                  >
                    <div class="text-xs font-medium text-[var(--on-surface)] hover:text-[var(--primary)] truncate">
                      {{ pred.title }}
                    </div>
                    <div class="flex items-center gap-1 text-[11px]">
                      @if (pred.isCompleted) {
                        <span class="inline-flex items-center gap-1 text-[var(--primary)]">
                          <lucide-icon name="check-circle-2" [size]="11" aria-hidden="true"></lucide-icon>
                          <span>Đã hoàn thành</span>
                        </span>
                      } @else {
                        <span class="inline-flex items-center gap-1 text-[var(--warning)]">
                          <lucide-icon name="lock" [size]="11" aria-hidden="true"></lucide-icon>
                          <span>Chưa hoàn thành</span>
                        </span>
                      }
                    </div>
                  </button>

                  <button
                    type="button"
                    data-testid="remove-predecessor-btn"
                    [disabled]="dependencyMutating()"
                    (click)="removeDependency.emit({ taskId: current.id, predecessorId: pred.id })"
                    [attr.aria-label]="'Gỡ nhiệm vụ tiền đề ' + pred.title"
                    title="Gỡ phụ thuộc tiền đề"
                    class="p-1 rounded-md text-[var(--on-surface-variant)] hover:text-[var(--error)] hover:bg-[var(--error-soft)] cursor-pointer shrink-0 transition-colors"
                  >
                    <lucide-icon name="x" [size]="13" aria-hidden="true"></lucide-icon>
                  </button>
                </li>
              }
            </ul>
          }

          <details [hidden]="predecessorCandidates().length === 0">
            <summary class="w-fit cursor-pointer rounded text-sm font-medium text-[var(--primary)] focus-visible:ring-2 focus-visible:ring-[var(--ring)]">
              Thêm nhiệm vụ tiên đề
            </summary>
            <div class="mt-3 flex items-center gap-2">
            <label for="add-predecessor-select" class="sr-only">Chọn nhiệm vụ tiền đề để thêm</label>
            <select
              id="add-predecessor-select"
              data-testid="add-predecessor-select"
              [disabled]="dependencyMutating() || predecessorCandidates().length === 0"
              [ngModel]="selectedCandidateId()"
              (ngModelChange)="selectedCandidateId.set($event)"
              class="min-w-0 flex-1 h-8 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2.5 text-xs text-[var(--on-surface)] disabled:opacity-50 focus:outline-none focus:border-[var(--primary)]"
            >
              <option value="">
                {{
                  predecessorCandidates().length > 0
                    ? 'Chọn nhiệm vụ tiền đề'
                    : 'Không có nhiệm vụ phù hợp để thêm'
                }}
              </option>
              @for (cand of predecessorCandidates(); track cand.id) {
                <option [value]="cand.id">{{ cand.title }}</option>
              }
            </select>

            <button
              type="button"
              data-testid="add-predecessor-btn"
              [disabled]="dependencyMutating() || !selectedCandidateId()"
              (click)="onAddPredecessor(current.id)"
              class="btn-pill-action outline !min-h-[2rem] !px-3 shrink-0"
            >
              <lucide-icon name="plus" [size]="12" aria-hidden="true"></lucide-icon>
              <span>Thêm</span>
            </button>
            </div>
          </details>
        </div>

      } @else {
        <!-- Empty inspector state -->
        <div class="py-16 px-4 text-center space-y-2.5" data-testid="inspector-empty-state">
          <div
            class="w-10 h-10 mx-auto rounded-lg bg-[var(--surface-container-low)] border border-[var(--outline-variant)] text-[var(--on-surface-variant)] flex items-center justify-center"
            aria-hidden="true"
          >
            <lucide-icon name="link-2" [size]="18"></lucide-icon>
          </div>
          <h2 class="font-sans text-sm font-semibold text-[var(--on-surface)]">Chi tiết nhiệm vụ</h2>
          <p class="text-xs text-[var(--on-surface-variant)] leading-relaxed max-w-xs mx-auto">
            Chọn một nhiệm vụ trong danh sách để xem mục tiêu học tập, tài liệu và sắp xếp thứ tự bài học trước–sau.
          </p>
        </div>
      }
    </section>
  `,
})
export class TaskInspectorPanelComponent {
  readonly task = input<TaskResponse | null>(null);
  readonly resolvedPredecessors = input<ResolvedPredecessorTask[]>([]);
  readonly predecessorCandidates = input<TaskResponse[]>([]);
  readonly dependencyMutating = input<boolean>(false);
  readonly dependencyError = input<TaskApiError | null>(null);
  readonly selectPredecessor = output<string>();
  readonly addDependency = output<{ taskId: string; predecessorId: string }>();
  readonly removeDependency = output<{ taskId: string; predecessorId: string }>();
  readonly dismissDependencyError = output<void>();

  protected readonly selectedCandidateId = signal<string>('');

  protected readonly stalled = computed(() => {
    const t = this.task();
    return t ? isTaskStalled(t) : false;
  });

  protected readonly hasResources = computed(
    () => normalizeTaskResources(this.task()?.learning_resources).length > 0
  );

  protected readonly scheduleText = computed(() => {
    const t = this.task();
    return t ? formatTaskSchedule(t) : '';
  });

  protected readonly statusLabel = computed(() => {
    const t = this.task();
    if (!t) return '';
    if (t.status === 'COMPLETED') return 'Đã hoàn thành';
    if (t.status === 'IN_PROGRESS') return 'Đang học';
    if (t.scheduled_date) return 'Đã lên lịch';
    return 'Chưa xếp lịch';
  });

  protected readonly statusDotClass = computed(() => {
    const t = this.task();
    if (!t) return 'bg-[var(--outline)]';
    if (t.is_overdue && t.status !== 'COMPLETED') return 'bg-[var(--warning)]';
    if (t.status === 'COMPLETED' || t.status === 'IN_PROGRESS' || t.scheduled_date) {
      return 'bg-[var(--primary)]';
    }
    return 'bg-[var(--outline)]';
  });

  protected readonly eyebrowPath = computed(() => {
    const t = this.task();
    if (!t) return '';
    const parts: string[] = [];
    if (t.roadmap_title?.trim()) parts.push(t.roadmap_title.trim());
    if (t.milestone_title?.trim()) parts.push(t.milestone_title.trim());
    return parts.join(' › ');
  });

  protected onAddPredecessor(taskId: string): void {
    const predecessorId = this.selectedCandidateId();
    if (!predecessorId) {
      return;
    }
    this.addDependency.emit({ taskId, predecessorId });
    this.selectedCandidateId.set('');
  }
}
