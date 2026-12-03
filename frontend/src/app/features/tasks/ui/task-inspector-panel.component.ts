import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  GitBranch,
  LUCIDE_ICONS,
  Link2,
  Lock,
  LucideAngularModule,
  LucideIconProvider,
  Pencil,
  Play,
  Plus,
  X,
  Zap,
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
  imports: [FormsModule, RouterLink, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Calendar,
        CheckCircle2,
        GitBranch,
        Link2,
        Lock,
        Pencil,
        Play,
        Plus,
        X,
        Zap,
      }),
    },
  ],
  template: `
    <section
      aria-label="Chi tiết nhiệm vụ và đồ thị phụ thuộc DAG"
      data-testid="task-inspector-panel"
      class="p-5 sm:p-6 space-y-5"
    >
      @if (task(); as current) {
        <!-- Top Compact Action Strip -->
        <div class="flex items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              data-testid="inspector-edit-btn"
              (click)="editTask.emit(current)"
              class="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/60 hover:bg-[var(--surface-container-low)] text-xs font-medium text-[var(--on-surface)] cursor-pointer transition-colors"
            >
              <lucide-icon name="pencil" [size]="12" aria-hidden="true"></lucide-icon>
              <span>Chỉnh sửa</span>
            </button>

            @if (current.status !== 'COMPLETED' && current.status !== 'CANCELLED') {
              <button
                type="button"
                data-testid="inspector-reschedule-btn"
                (click)="rescheduleTask.emit(current)"
                class="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/60 hover:bg-[var(--surface-container-low)] text-xs font-medium text-[var(--on-surface)] cursor-pointer transition-colors"
              >
                <lucide-icon name="calendar" [size]="12" aria-hidden="true"></lucide-icon>
                <span>Dời lịch</span>
              </button>

              <button
                type="button"
                [disabled]="launchingMvs()"
                (click)="startMvs.emit(current)"
                class="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-low)]/60 hover:bg-[var(--surface-container-low)] text-xs font-medium text-[var(--on-surface)] disabled:opacity-50 cursor-pointer transition-colors"
              >
                <lucide-icon name="zap" [size]="12" aria-hidden="true"></lucide-icon>
                <span>{{ launchingMvs() ? 'Đang mở...' : 'MVS 15p' }}</span>
              </button>
            }
          </div>

          @if (showCloseButton()) {
            <button
              type="button"
              (click)="closePanel.emit()"
              aria-label="Đóng bảng chi tiết nhiệm vụ"
              class="p-1.5 rounded-md text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-low)] cursor-pointer shrink-0"
            >
              <lucide-icon name="x" [size]="16" aria-hidden="true"></lucide-icon>
            </button>
          }
        </div>

        <!-- Title & Breadcrumb -->
        <div class="space-y-1">
          <h2 class="font-sans text-lg font-semibold text-[var(--on-surface)] leading-snug break-words">
            {{ current.title }}
          </h2>
          @if (eyebrowPath()) {
            <p class="text-xs text-[var(--on-surface-variant)] truncate">{{ eyebrowPath() }}</p>
          }
        </div>

        <!-- 2-Column Linear Property Sheet -->
        <dl class="grid grid-cols-[6.25rem_1fr] gap-y-2.5 gap-x-4 py-4 border-y border-[var(--hairline-subtle)] text-xs">
          <dt class="text-[var(--on-surface-variant)] font-normal">Trạng thái</dt>
          <dd class="m-0 flex flex-wrap items-center gap-x-2 gap-y-1 font-medium text-[var(--on-surface)]">
            <span class="inline-flex items-center gap-1.5">
              <span
                class="w-2 h-2 rounded-full shrink-0"
                [class]="statusDotClass()"
                aria-hidden="true"
              ></span>
              <span>{{ statusLabel() }}</span>
              <span class="text-[var(--on-surface-variant)] font-normal">&middot; {{ scheduleText() }}</span>
            </span>
            @if (current.is_overdue && current.status !== 'COMPLETED') {
              <span class="text-[var(--error)] font-semibold">&middot; Quá hạn</span>
            }
            @if (stalled() && current.status !== 'COMPLETED') {
              <span class="text-[var(--intelligence)] font-semibold">&middot; Đình trệ</span>
            }
            @if (current.is_blocked && current.status !== 'COMPLETED') {
              <span class="text-[var(--warning)] font-semibold">&middot; Bị chặn</span>
            }
          </dd>

          <dt class="text-[var(--on-surface-variant)] font-normal">Thời lượng</dt>
          <dd class="m-0 ff-tabular font-medium text-[var(--on-surface)]">
            {{ current.estimated_minutes }} phút
          </dd>

          <dt class="text-[var(--on-surface-variant)] font-normal">Đã dời</dt>
          <dd
            class="m-0 ff-tabular font-medium"
            [class]="stalled() ? 'text-[var(--intelligence)]' : 'text-[var(--on-surface)]'"
          >
            {{ current.reschedule_count }} lần
          </dd>

          <dt class="text-[var(--on-surface-variant)] font-normal">Mở khóa</dt>
          <dd class="m-0 ff-tabular font-medium text-[var(--on-surface)]">
            {{ current.out_degree ?? 0 }} task
          </dd>
        </dl>

        <!-- Description, Outcomes & Completion Criteria -->
        @if (current.description || (current.learning_outcomes?.length ?? 0) > 0 || current.completion_criteria) {
          <div class="space-y-3.5 pb-4 border-b border-[var(--hairline-subtle)]">
            @if (current.description) {
              <div class="space-y-1.5">
                <h3 class="font-sans text-xs font-semibold text-[var(--on-surface)]">
                  Mô tả nhiệm vụ
                </h3>
                <p class="text-xs sm:text-[13px] text-[var(--on-surface-variant)] leading-relaxed whitespace-pre-line break-words">
                  {{ current.description }}
                </p>
              </div>
            }

            @if ((current.learning_outcomes?.length ?? 0) > 0) {
              <div class="space-y-1.5">
                <h3 class="font-sans text-xs font-semibold text-[var(--on-surface)]">
                  Kết quả học tập dự kiến
                </h3>
                <ul class="space-y-1 pl-4 list-disc text-xs sm:text-[13px] text-[var(--on-surface-variant)]">
                  @for (outcome of current.learning_outcomes ?? []; track $index) {
                    <li class="leading-relaxed">{{ outcome }}</li>
                  }
                </ul>
              </div>
            }

            @if (current.completion_criteria) {
              <div class="space-y-1">
                <h3 class="font-sans text-xs font-semibold text-[var(--on-surface)]">
                  Tiêu chí hoàn thành
                </h3>
                <p class="text-xs sm:text-[13px] text-[var(--on-surface-variant)] leading-relaxed border-l-2 border-[var(--outline-variant)] pl-3">
                  {{ current.completion_criteria }}
                </p>
              </div>
            }
          </div>
        }

        <!-- Learning Resources -->
        @if (hasResources()) {
          <div
            class="pb-4 border-b border-[var(--hairline-subtle)]"
            data-testid="inspector-task-resources"
          >
            <ff-task-resource-list
              [resources]="current.learning_resources"
              mode="list"
              heading="Tài liệu học tập"
            />
          </div>
        }

        <!-- DAG Dependency Manager (UC-11) -->
        <div class="space-y-2.5" data-testid="dag-dependency-section">
          <div class="flex items-center justify-between gap-2">
            <h3 class="font-sans text-xs font-semibold text-[var(--on-surface)] flex items-center gap-1.5">
              <lucide-icon name="git-branch" [size]="13" aria-hidden="true"></lucide-icon>
              <span>Phụ thuộc tiên quyết (DAG)</span>
            </h3>
            <span class="ff-tabular text-[11px] text-[var(--on-surface-variant)]">
              {{ resolvedPredecessors().length }} tiền đề
            </span>
          </div>

          @if (dependencyError(); as depErr) {
            <div
              role="alert"
              data-testid="dependency-error-alert"
              class="p-2.5 rounded-lg border border-[var(--error)]/40 bg-[var(--error-soft)] text-xs text-[var(--error)] space-y-1"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="font-semibold flex items-center gap-1">
                  <lucide-icon name="alert-triangle" [size]="12" aria-hidden="true"></lucide-icon>
                  <span>{{ depErr.code === 'DEPENDENCY_CYCLE_DETECTED' ? 'Phát hiện vòng lặp phụ thuộc' : 'Không thể cập nhật phụ thuộc' }}</span>
                </span>
                <button
                  type="button"
                  (click)="dismissDependencyError.emit()"
                  aria-label="Đóng thông báo lỗi phụ thuộc"
                  class="p-0.5 hover:opacity-80 cursor-pointer"
                >
                  <lucide-icon name="x" [size]="12" aria-hidden="true"></lucide-icon>
                </button>
              </div>
              <p class="leading-snug text-[var(--on-surface)]">{{ depErr.message }}</p>
              @if (depErr.code) {
                <div class="ff-tabular text-[10px] opacity-80">Mã lỗi: {{ depErr.code }}</div>
              }
            </div>
          }

          @if (resolvedPredecessors().length === 0) {
            <p class="text-xs text-[var(--on-surface-variant)]">
              Chưa có nhiệm vụ tiền đề nào. Nhiệm vụ này có thể thực hiện độc lập.
            </p>
          } @else {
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

          <!-- Add Predecessor Form -->
          <div class="flex items-center gap-1.5 pt-1">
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
                    ? '+ Thêm task tiền đề trong lộ trình...'
                    : 'Không còn task phù hợp để gắn'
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
        </div>

        <!-- Bottom Primary CTA -->
        @if (current.status !== 'COMPLETED' && current.status !== 'CANCELLED') {
          <div class="pt-3 border-t border-[var(--hairline-subtle)]">
            <a
              [routerLink]="['/workspace']"
              [queryParams]="{ taskId: current.id }"
              class="btn-pill-action primary w-full min-h-10 text-sm font-medium"
            >
              <lucide-icon name="play" [size]="15" aria-hidden="true"></lucide-icon>
              <span>Bắt đầu phiên học ({{ current.estimated_minutes }}p)</span>
            </a>
          </div>
        }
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
            Chọn một nhiệm vụ trong hàng đợi để xem mục tiêu học tập, tài liệu và quản lý phụ thuộc tiên quyết (DAG).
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
  readonly launchingMvs = input<boolean>(false);
  readonly showCloseButton = input<boolean>(false);

  readonly editTask = output<TaskResponse>();
  readonly rescheduleTask = output<TaskResponse>();
  readonly startMvs = output<TaskResponse>();
  readonly selectPredecessor = output<string>();
  readonly addDependency = output<{ taskId: string; predecessorId: string }>();
  readonly removeDependency = output<{ taskId: string; predecessorId: string }>();
  readonly dismissDependencyError = output<void>();
  readonly closePanel = output<void>();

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
