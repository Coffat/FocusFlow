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
import { AppConfirmService } from '@core/services/app-confirm.service';
import {
  CreateTaskRequest,
  MilestoneResponse,
  RoadmapResponse,
  TaskApiError,
  TaskResponse,
  UpdateTaskRequest,
  toLocalIsoDateTime,
} from '../../../models/task.model';
import { TaskResourceListComponent } from '@shared/ui/task-resource-list/task-resource-list.component';
import {
  LearningResourcePayload,
  normalizeTaskResources,
  toLearningResourcePayload,
} from '@shared/ui/task-resource-list/task-resource.utils';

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
  templateUrl: './task-form-dialog.component.html',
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
