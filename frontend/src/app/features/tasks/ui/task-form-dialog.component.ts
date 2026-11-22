import {
  ChangeDetectionStrategy,
  ChangeDetectorRef,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import {
  FormBuilder,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Dialog } from 'primeng/dialog';
import {
  AlertTriangle,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import { AppConfirmService } from '../../../core/services/app-confirm.service';
import {
  CreateTaskRequest,
  MilestoneResponse,
  RoadmapResponse,
  TaskApiError,
  TaskResponse,
  UpdateTaskRequest,
  toLocalIsoDateTime,
} from '../models/task.model';
import { TaskResourceListComponent } from '../../../shared/components/task-resource-list/task-resource-list.component';
import {
  LearningResourcePayload,
  normalizeTaskResources,
  toLearningResourcePayload,
} from '../../../shared/components/task-resource-list/task-resource.utils';

@Component({
  selector: 'ff-task-form-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink, Dialog, LucideAngularModule, TaskResourceListComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ AlertTriangle }),
    },
  ],
  template: `
    <p-dialog
      [visible]="visible()"
      (visibleChange)="onDialogVisibleChange($event)"
      [modal]="true"
      [draggable]="false"
      [resizable]="false"
      [dismissableMask]="true"
      [style]="{ width: 'min(94vw, 34rem)' }"
      [header]="isEditMode() ? 'Chỉnh sửa nhiệm vụ học tập' : 'Tạo nhiệm vụ thủ công'"
      data-testid="task-form-dialog"
    >
      <div class="space-y-4 pt-1">
        @if (apiError(); as err) {
          <div
            role="alert"
            data-testid="task-form-error"
            class="p-3 rounded-lg border text-xs space-y-1"
            [class]="
              isSoftOverflowError()
                ? 'border-[var(--warning)]/50 bg-[var(--warning-soft)] text-[var(--on-surface)]'
                : 'border-[var(--error)]/40 bg-[var(--error-soft)] text-[var(--error)]'
            "
          >
            <div class="font-semibold flex items-center gap-1.5">
              <lucide-icon name="alert-triangle" [size]="13" aria-hidden="true"></lucide-icon>
              <span>{{ err.message }}</span>
            </div>
            @if (err.code) {
              <div class="ff-tabular text-[11px] opacity-80">Mã lỗi: {{ err.code }}</div>
            }
          </div>
        }

        @if (!isEditMode() && roadmaps().length === 0) {
          <div class="p-4 rounded-xl border border-[var(--warning)]/40 bg-[var(--warning-soft)] text-xs space-y-2.5 text-[var(--on-surface)]">
            <p class="leading-relaxed">
              Bạn cần có ít nhất một Lộ trình học tập trước khi tạo nhiệm vụ thủ công.
            </p>
            <a
              routerLink="/roadmaps"
              (click)="onDialogVisibleChange(false)"
              class="btn-pill-action primary"
            >
              Đi tới Lộ trình học tập
            </a>
          </div>
        } @else {
          <form [formGroup]="form" (ngSubmit)="onSubmit()" class="space-y-3.5">
            @if (!isEditMode()) {
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div class="space-y-1">
                  <label for="task-form-roadmap" class="block text-xs font-semibold text-[var(--on-surface)]">
                    Lộ trình *
                  </label>
                  <select
                    id="task-form-roadmap"
                    formControlName="roadmapId"
                    (change)="onRoadmapSelectChange()"
                    class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2.5 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                  >
                    @for (rm of roadmaps(); track rm.id) {
                      <option [value]="rm.id">{{ rm.title }}</option>
                    }
                  </select>
                </div>

                <div class="space-y-1">
                  <label for="task-form-milestone" class="block text-xs font-semibold text-[var(--on-surface)]">
                    Cột mốc (Milestone) *
                  </label>
                  <select
                    id="task-form-milestone"
                    formControlName="milestoneId"
                    data-testid="task-form-milestone-select"
                    class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2.5 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                  >
                    @for (ms of currentMilestones(); track ms.id) {
                      <option [value]="ms.id">{{ ms.sequence_order }}. {{ ms.title }}</option>
                    }
                  </select>
                  @if (!form.controls.milestoneId.value && (form.controls.milestoneId.touched || submitAttempted())) {
                    <p
                      role="alert"
                      data-testid="task-form-milestone-error"
                      class="text-[11px] text-[var(--error)]"
                    >
                      Vui lòng chọn cột mốc (Milestone) cho nhiệm vụ.
                    </p>
                  }
                </div>
              </div>
            } @else if (editingTask(); as task) {
              <div class="px-3 py-2 rounded-lg bg-[var(--surface-container-low)] border border-[var(--outline-variant)] text-xs text-[var(--on-surface-variant)]">
                Lộ trình: <strong class="text-[var(--on-surface)]">{{ task.roadmap_title || 'Lộ trình hiện tại' }}</strong>
                @if (task.milestone_title) {
                  <span> &rsaquo; {{ task.milestone_title }}</span>
                }
              </div>
            }

            <div class="space-y-1">
              <label for="task-form-title" class="block text-xs font-semibold text-[var(--on-surface)]">
                Tiêu đề nhiệm vụ *
              </label>
              <input
                id="task-form-title"
                type="text"
                formControlName="title"
                data-testid="task-form-title-input"
                placeholder="Ví dụ: Ôn tập SQL Indexing và B-Tree"
                class="w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)]/70 focus:outline-none focus:border-[var(--primary)]"
              />
              @if (form.controls.title.touched && form.controls.title.invalid) {
                <p class="text-[11px] text-[var(--error)]">
                  Vui lòng nhập tiêu đề nhiệm vụ (tối đa 200 ký tự).
                </p>
              }
            </div>

            <div class="space-y-1">
              <label for="task-form-description" class="block text-xs font-semibold text-[var(--on-surface)]">
                Mô tả (tùy chọn)
              </label>
              <textarea
                id="task-form-description"
                rows="3"
                formControlName="description"
                data-testid="task-form-description-input"
                placeholder="Ghi chú nội dung, tài liệu hoặc mục tiêu cần đạt..."
                class="w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-2.5 text-sm text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)]/70 focus:outline-none focus:border-[var(--primary)]"
              ></textarea>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div class="space-y-1">
                <label for="task-form-minutes" class="block text-xs font-semibold text-[var(--on-surface)]">
                  Thời lượng (15–240 phút) *
                </label>
                <input
                  id="task-form-minutes"
                  type="number"
                  min="15"
                  max="240"
                  formControlName="estimatedMinutes"
                  data-testid="task-form-minutes-input"
                  class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                />
                @if (form.controls.estimatedMinutes.touched && form.controls.estimatedMinutes.invalid) {
                  <p class="text-[11px] text-[var(--error)]">
                    Thời lượng hợp lệ từ 15 đến 240 phút.
                  </p>
                }
              </div>

              @if (!isEditMode()) {
                <div class="space-y-1">
                  <label for="task-form-date" class="block text-xs font-semibold text-[var(--on-surface)]">
                    Ngày học (để trống = Backlog)
                  </label>
                  <input
                    id="task-form-date"
                    type="date"
                    formControlName="scheduledDate"
                    class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                  />
                </div>
              }
            </div>

            @if (!isEditMode() && form.controls.scheduledDate.value) {
              <div class="grid grid-cols-2 gap-3">
                <div class="space-y-1">
                  <label for="task-form-start" class="block text-xs font-semibold text-[var(--on-surface)]">
                    Giờ bắt đầu
                  </label>
                  <input
                    id="task-form-start"
                    type="time"
                    formControlName="scheduledStartTime"
                    class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                  />
                </div>
                <div class="space-y-1">
                  <label for="task-form-end" class="block text-xs font-semibold text-[var(--on-surface)]">
                    Giờ kết thúc
                  </label>
                  <input
                    id="task-form-end"
                    type="time"
                    formControlName="scheduledEndTime"
                    class="ff-tabular w-full h-9 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 text-sm text-[var(--on-surface)] focus:outline-none focus:border-[var(--primary)]"
                  />
                </div>
                @if (isTimeRangeInvalid()) {
                  <p
                    role="alert"
                    data-testid="task-form-time-error"
                    class="col-span-2 text-[11px] text-[var(--error)]"
                  >
                    Giờ kết thúc phải sau giờ bắt đầu.
                  </p>
                }
              </div>
            }

            @if (!isEditMode()) {
              <label
                class="flex items-start gap-2.5 p-2.5 rounded-lg border text-xs cursor-pointer transition-colors"
                [class]="
                  isSoftOverflowError()
                    ? 'border-[var(--warning)] bg-[var(--warning-soft)] text-[var(--on-surface)]'
                    : 'border-[var(--outline-variant)] bg-[var(--surface-container-low)] text-[var(--on-surface-variant)]'
                "
              >
                <input
                  type="checkbox"
                  formControlName="confirmSoftOverflow"
                  data-testid="task-form-soft-overflow-checkbox"
                  class="mt-0.5 h-4 w-4 accent-[var(--primary)]"
                />
                <span class="leading-snug">
                  Xác nhận cho phép <strong>Soft Overflow (&le; 30 phút)</strong> vượt khung giờ rảnh trong ngày nếu cần (BUSR-04).
                </span>
              </label>
            }

            <div class="hidden">
              <button type="submit" aria-hidden="true" tabindex="-1"></button>
            </div>
          </form>

          <div
            class="pt-2 border-t border-[var(--outline-variant)]"
            data-testid="task-form-resources"
          >
            <ff-task-resource-list
              [resources]="draftResources()"
              mode="editable"
              heading="Tài liệu học tập"
              emptyText="Chưa có tài liệu đính kèm. Bấm Thêm tài liệu để gắn liên kết học tập."
              [readonly]="submitting()"
              (resourcesChange)="onResourcesChange($event)"
            />
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-[var(--outline-variant)]">
            <button
              type="button"
              (click)="onDialogVisibleChange(false)"
              class="btn-pill-action outline"
            >
              Hủy
            </button>
            <button
              type="button"
              data-testid="submit-task-form-btn"
              [disabled]="submitting() || !canSubmit()"
              (click)="onSubmit()"
              class="btn-pill-action primary"
            >
              @if (submitting()) {
                <span>Đang lưu...</span>
              } @else {
                <span>{{ isEditMode() ? 'Lưu thay đổi' : 'Tạo nhiệm vụ' }}</span>
              }
            </button>
          </div>
        }
      </div>
    </p-dialog>
  `,
})
export class TaskFormDialogComponent {
  private readonly fb = inject(FormBuilder);
  private readonly appConfirm = inject(AppConfirmService);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly dialogRef = viewChild(Dialog);

  readonly visible = input<boolean>(false);
  readonly editingTask = input<TaskResponse | null>(null);
  readonly roadmaps = input<RoadmapResponse[]>([]);
  readonly milestonesByRoadmap = input<Record<string, MilestoneResponse[]>>({});
  readonly defaultRoadmapId = input<string>('');
  readonly submitting = input<boolean>(false);
  readonly apiError = input<TaskApiError | null>(null);

  readonly visibleChange = output<boolean>();
  readonly roadmapChanged = output<string>();
  readonly submitCreate = output<CreateTaskRequest>();
  readonly submitUpdate = output<{ taskId: string; payload: UpdateTaskRequest }>();

  protected readonly submitAttempted = signal<boolean>(false);
  protected readonly draftResources = signal<LearningResourcePayload[]>([]);
  protected readonly resourcesDirty = signal<boolean>(false);

  protected readonly isEditMode = computed(() => this.editingTask() !== null);

  protected readonly isSoftOverflowError = computed(
    () => this.apiError()?.code === 'SOFT_OVERFLOW_CONFIRMATION_REQUIRED'
  );

  protected readonly form = this.fb.nonNullable.group({
    roadmapId: [''],
    milestoneId: [''],
    title: ['', [Validators.required, Validators.maxLength(200)]],
    description: [''],
    estimatedMinutes: [45, [Validators.required, Validators.min(15), Validators.max(240)]],
    scheduledDate: [''],
    scheduledStartTime: ['19:00'],
    scheduledEndTime: ['19:45'],
    confirmSoftOverflow: [false],
  });

  protected readonly currentMilestones = computed<MilestoneResponse[]>(() => {
    const rmId = this.form.controls.roadmapId.value;
    if (!rmId) return [];
    return this.milestonesByRoadmap()[rmId] ?? [];
  });

  constructor() {
    effect(() => {
      const isOpen = this.visible();
      const edit = this.editingTask();
      const roadmaps = this.roadmaps();
      const defaultRmId = this.defaultRoadmapId();

      if (!isOpen) {
        return;
      }

      untracked(() => {
        this.submitAttempted.set(false);
        this.resourcesDirty.set(false);
        if (edit) {
          this.draftResources.set(
            normalizeTaskResources(edit.learning_resources).map(toLearningResourcePayload)
          );
          this.form.reset({
            roadmapId: edit.roadmap_id,
            milestoneId: edit.milestone_id,
            title: edit.title,
            description: edit.description ?? '',
            estimatedMinutes: edit.estimated_minutes,
            scheduledDate: edit.scheduled_date ?? '',
            scheduledStartTime: '19:00',
            scheduledEndTime: '19:45',
            confirmSoftOverflow: false,
          });
        } else {
          this.draftResources.set([]);
          const pickedRoadmapId = defaultRmId || roadmaps[0]?.id || '';
          const milestones = pickedRoadmapId
            ? this.milestonesByRoadmap()[pickedRoadmapId] ?? []
            : [];
          this.form.reset({
            roadmapId: pickedRoadmapId,
            milestoneId: milestones[0]?.id ?? '',
            title: '',
            description: '',
            estimatedMinutes: 45,
            scheduledDate: '',
            scheduledStartTime: '19:00',
            scheduledEndTime: '19:45',
            confirmSoftOverflow: false,
          });
          if (pickedRoadmapId && milestones.length === 0) {
            this.roadmapChanged.emit(pickedRoadmapId);
          }
        }
      });
    });

    // Auto-select first milestone once loaded for current roadmap in create mode
    effect(() => {
      const isOpen = this.visible();
      const isEdit = this.isEditMode();
      const map = this.milestonesByRoadmap();
      if (!isOpen || isEdit) {
        return;
      }
      untracked(() => {
        const rmId = this.form.controls.roadmapId.value;
        const list = rmId ? map[rmId] ?? [] : [];
        const currentMs = this.form.controls.milestoneId.value;
        if (list.length > 0 && !list.some((m) => m.id === currentMs)) {
          this.form.controls.milestoneId.setValue(list[0].id);
        }
      });
    });
  }

  protected isTimeRangeInvalid(): boolean {
    if (this.isEditMode()) {
      return false;
    }
    const val = this.form.getRawValue();
    if (!val.scheduledDate.trim() || !val.scheduledStartTime || !val.scheduledEndTime) {
      return false;
    }
    return val.scheduledStartTime >= val.scheduledEndTime;
  }

  protected canSubmit(): boolean {
    const val = this.form.getRawValue();
    const titleOk = val.title.trim().length > 0 && val.title.trim().length <= 200;
    const minsOk =
      Number.isFinite(val.estimatedMinutes) &&
      val.estimatedMinutes >= 15 &&
      val.estimatedMinutes <= 240;

    if (this.isEditMode()) {
      return titleOk && minsOk;
    }
    if (this.isTimeRangeInvalid()) {
      return false;
    }
    return Boolean(val.roadmapId && val.milestoneId && titleOk && minsOk);
  }

  protected onRoadmapSelectChange(): void {
    const rmId = this.form.controls.roadmapId.value;
    const cached = rmId ? this.milestonesByRoadmap()[rmId] ?? [] : [];
    this.form.controls.milestoneId.setValue(cached[0]?.id ?? '');
    if (rmId) {
      this.roadmapChanged.emit(rmId);
    }
  }

  protected onResourcesChange(next: LearningResourcePayload[]): void {
    this.draftResources.set(next);
    this.resourcesDirty.set(true);
  }

  protected async onDialogVisibleChange(next: boolean): Promise<void> {
    if (next) {
      this.visibleChange.emit(true);
      return;
    }
    if (this.form.dirty || this.resourcesDirty()) {
      const confirmed = await this.appConfirm.confirmDiscardUnsaved();
      if (!confirmed) {
        const dlg = this.dialogRef();
        if (dlg) {
          dlg.visible = true;
        }
        this.cdr.markForCheck();
        return;
      }
    }
    this.visibleChange.emit(false);
  }

  protected onSubmit(): void {
    this.submitAttempted.set(true);
    this.form.markAllAsTouched();
    if (!this.canSubmit()) {
      return;
    }

    const val = this.form.getRawValue();
    const trimmedTitle = val.title.trim();
    const trimmedDesc = val.description.trim();

    const edit = this.editingTask();
    if (edit) {
      const payload: UpdateTaskRequest = {
        title: trimmedTitle,
        description: trimmedDesc || null,
        estimated_minutes: Math.round(val.estimatedMinutes),
        ...(this.resourcesDirty()
          ? {
              learning_resources: this.draftResources().map((res) => ({
                title: res.title,
                url: res.url,
                type: res.type,
                description: res.description ?? null,
              })),
            }
          : {}),
      };
      this.submitUpdate.emit({ taskId: edit.id, payload });
      return;
    }

    const scheduledDate = val.scheduledDate.trim() || null;
    const resourcesForCreate = this.draftResources().map((res) => ({
      title: res.title,
      url: res.url,
      type: res.type,
      description: res.description ?? null,
    }));
    const payload: CreateTaskRequest = {
      roadmap_id: val.roadmapId,
      milestone_id: val.milestoneId,
      title: trimmedTitle,
      description: trimmedDesc || null,
      estimated_minutes: Math.round(val.estimatedMinutes),
      ...(resourcesForCreate.length > 0 ? { learning_resources: resourcesForCreate } : {}),
      scheduled_date: scheduledDate,
      scheduled_start: scheduledDate
        ? toLocalIsoDateTime(scheduledDate, val.scheduledStartTime)
        : null,
      scheduled_end: scheduledDate
        ? toLocalIsoDateTime(scheduledDate, val.scheduledEndTime)
        : null,
      confirm_soft_overflow: val.confirmSoftOverflow,
    };
    this.submitCreate.emit(payload);
  }
}
