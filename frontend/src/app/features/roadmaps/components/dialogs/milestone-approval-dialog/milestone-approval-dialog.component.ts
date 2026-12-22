import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Info,
  LUCIDE_ICONS,
  Layers,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  X,
  Zap,
} from 'lucide-angular';
import { RoadmapService } from '../../../services/roadmap.service';
import {
  MilestoneUpsertItemSchema,
  StreamingMilestonePreview,
} from '../../../models/roadmap.model';
import { FitCapacityScopePanelComponent } from '../../shared/fit-capacity-scope-panel/fit-capacity-scope-panel.component';

export interface EditableMilestoneEntry {
  readonly milestone: MilestoneUpsertItemSchema;
  readonly flatIndex: number;
}

export interface EditableMilestonePhaseGroup {
  readonly key: string;
  readonly phaseOrder: number;
  readonly phaseName: string;
  readonly entries: EditableMilestoneEntry[];
  readonly totalHours: number;
}

export interface StreamingMilestonePhaseGroup {
  readonly key: string;
  readonly phaseOrder: number;
  readonly phaseName: string;
  readonly items: StreamingMilestonePreview[];
  readonly totalHours: number;
}

const UNASSIGNED_PHASE_ORDER = 9999;
const UNASSIGNED_PHASE_NAME = 'Giai đoạn khác';

@Component({
  selector: 'app-milestone-approval-dialog',
  standalone: true,
  imports: [CommonModule, FormsModule, LucideAngularModule, FitCapacityScopePanelComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        ArrowDown,
        ArrowUp,
        CheckCircle2,
        ChevronDown,
        ChevronRight,
        Clock,
        Info,
        Layers,
        Plus,
        SlidersHorizontal,
        Sparkles,
        Trash2,
        X,
        Zap,
      }),
    },
  ],
  templateUrl: './milestone-approval-dialog.component.html',
  styleUrl: './milestone-approval-dialog.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MilestoneApprovalDialogComponent {
  readonly roadmapService = inject(RoadmapService);

  readonly targetCapacityHours = input<number>(120);
  readonly backendHardCapacityHours = input<number | null>(null);

  readonly backToStep2 = output<void>();
  readonly generateMilestones = output<string | undefined>();
  readonly saveMilestones = output<MilestoneUpsertItemSchema[]>();
  readonly approveMilestones = output<void>();
  readonly approveFitCapacity = output<number>();
  readonly regenerateFitCapacity = output<void>();

  readonly additionalContext = signal<string>('');
  readonly isContextExpanded = signal<boolean>(false);
  readonly collapsedPhaseKeys = signal<Record<string, boolean>>({});

  readonly editableMilestones = computed<MilestoneUpsertItemSchema[]>(() =>
    this.roadmapService.editableMilestones()
  );

  readonly streamingMilestones = computed<StreamingMilestonePreview[]>(() =>
    this.roadmapService.streamingMilestones()
  );

  readonly hasStreamingPreview = computed<boolean>(
    () => this.roadmapService.isGeneratingStream() && this.streamingMilestones().length > 0
  );

  readonly sseProgress = computed(() => this.roadmapService.sseProgress());

  readonly currentStageBadgeText = computed<string>(() => {
    const sse = this.sseProgress();
    if (sse.progress >= 50 || sse.stage === 'VALIDATING_TIER_1_2_3') {
      return 'Giai đoạn 2/2: Cân đối thời lượng';
    }
    return 'Giai đoạn 1/2: Thiết kế cột mốc';
  });

  readonly hasPhaseGrouping = computed<boolean>(() =>
    this.editableMilestones().some(ms => Boolean(ms.phase_name?.trim()))
  );

  readonly hasStreamingPhaseGrouping = computed<boolean>(() =>
    this.streamingMilestones().some(ms => Boolean(ms.phase_name?.trim()))
  );

  readonly editablePhaseGroups = computed<EditableMilestonePhaseGroup[]>(() => {
    const list = this.editableMilestones();
    if (!this.hasPhaseGrouping()) {
      return [];
    }

    const groupMap = new Map<
      string,
      { phaseOrder: number; phaseName: string; entries: EditableMilestoneEntry[] }
    >();

    list.forEach((milestone, flatIndex) => {
      const normalizedName = milestone.phase_name?.trim() || UNASSIGNED_PHASE_NAME;
      const normalizedOrder =
        typeof milestone.phase_order === 'number' && milestone.phase_order >= 1
          ? milestone.phase_order
          : UNASSIGNED_PHASE_ORDER;
      const key = `${normalizedOrder}::${normalizedName}`;
      const existing = groupMap.get(key);
      if (existing) {
        existing.entries.push({ milestone, flatIndex });
      } else {
        groupMap.set(key, {
          phaseOrder: normalizedOrder,
          phaseName: normalizedName,
          entries: [{ milestone, flatIndex }],
        });
      }
    });

    return Array.from(groupMap.entries())
      .map(([key, group]) => {
        const sortedEntries = [...group.entries].sort(
          (a, b) =>
            (a.milestone.sequence_order || a.flatIndex + 1) -
              (b.milestone.sequence_order || b.flatIndex + 1) ||
            a.flatIndex - b.flatIndex
        );
        const subtotal = sortedEntries.reduce(
          (sum, entry) => sum + this.effortMinutesToHours(entry.milestone.estimated_effort_minutes),
          0
        );
        return {
          key,
          phaseOrder: group.phaseOrder,
          phaseName: group.phaseName,
          entries: sortedEntries,
          totalHours: Math.round(subtotal * 10) / 10,
        };
      })
      .sort(
        (a, b) =>
          a.phaseOrder - b.phaseOrder || a.phaseName.localeCompare(b.phaseName, 'vi')
      );
  });

  readonly streamingPhaseGroups = computed<StreamingMilestonePhaseGroup[]>(() => {
    const list = this.streamingMilestones();
    if (!this.hasStreamingPhaseGrouping()) {
      return [];
    }

    const groupMap = new Map<
      string,
      { phaseOrder: number; phaseName: string; items: StreamingMilestonePreview[] }
    >();

    for (const item of list) {
      const normalizedName = item.phase_name?.trim() || UNASSIGNED_PHASE_NAME;
      const normalizedOrder =
        typeof item.phase_order === 'number' && item.phase_order >= 1
          ? item.phase_order
          : UNASSIGNED_PHASE_ORDER;
      const key = `${normalizedOrder}::${normalizedName}`;
      const existing = groupMap.get(key);
      if (existing) {
        existing.items.push(item);
      } else {
        groupMap.set(key, {
          phaseOrder: normalizedOrder,
          phaseName: normalizedName,
          items: [item],
        });
      }
    }

    return Array.from(groupMap.entries())
      .map(([key, group]) => {
        const sortedItems = [...group.items].sort(
          (a, b) => a.sequence_order - b.sequence_order
        );
        const subtotal = sortedItems.reduce(
          (sum, item) => sum + this.effortMinutesToHours(item.estimated_effort_minutes),
          0
        );
        return {
          key,
          phaseOrder: group.phaseOrder,
          phaseName: group.phaseName,
          items: sortedItems,
          totalHours: Math.round(subtotal * 10) / 10,
        };
      })
      .sort(
        (a, b) =>
          a.phaseOrder - b.phaseOrder || a.phaseName.localeCompare(b.phaseName, 'vi')
      );
  });

  readonly totalEstimatedHours = computed<number>(() => {
    const list = this.editableMilestones();
    const sum = list.reduce(
      (acc, ms) => acc + this.effortMinutesToHours(ms.estimated_effort_minutes),
      0
    );
    return Math.round(sum * 10) / 10;
  });

  readonly showSeparateHardCapacity = computed<boolean>(() => {
    const hard = this.backendHardCapacityHours();
    return hard !== null && Math.abs(hard - this.targetCapacityHours()) >= 0.5;
  });

  readonly isHardCapacityTighter = computed<boolean>(() => {
    const hard = this.backendHardCapacityHours();
    return hard !== null && hard < this.targetCapacityHours() - 0.5;
  });

  readonly commitmentUtilizationPercent = computed<number | null>(() => {
    const target = this.targetCapacityHours();
    if (target <= 0) {
      return null;
    }
    return Math.round((this.totalEstimatedHours() / target) * 100);
  });

  readonly showUnderCommitmentAdvisory = computed<boolean>(() => {
    if (
      this.roadmapService.isGeneratingStream() ||
      this.editableMilestones().length === 0 ||
      this.roadmapService.isPreliminaryUnschedulable() ||
      this.roadmapService.requiresScopeApproval() ||
      this.roadmapService.preliminaryFeasibility()?.status === 'FIT_CAPACITY_REQUIRES_APPROVAL'
    ) {
      return false;
    }
    const target = this.targetCapacityHours();
    if (target < 40) {
      return false;
    }
    return this.totalEstimatedHours() < target * 0.5;
  });

  readonly isContextHighlighted = computed<boolean>(
    () => this.isContextExpanded() || this.additionalContext().trim().length > 0
  );

  effortMinutesToHours(minutes: number | null | undefined): number {
    if (typeof minutes === 'number' && !Number.isNaN(minutes) && minutes > 0) {
      return Math.max(0.5, Math.round((minutes / 60) * 10) / 10);
    }
    return 2;
  }

  getMilestoneHours(index: number): number {
    const ms = this.editableMilestones()[index];
    return this.effortMinutesToHours(ms?.estimated_effort_minutes);
  }

  isPhaseCollapsed(phaseKey: string): boolean {
    return Boolean(this.collapsedPhaseKeys()[phaseKey]);
  }

  togglePhaseCollapse(phaseKey: string): void {
    this.collapsedPhaseKeys.update(prev => ({
      ...prev,
      [phaseKey]: !prev[phaseKey],
    }));
  }

  toggleAdditionalContext(): void {
    this.isContextExpanded.update(v => !v);
  }

  onMilestoneHoursChange(index: number, value: number | string): void {
    const parsed = Number(value);
    if (!Number.isNaN(parsed) && parsed > 0) {
      const clampedHours = Math.min(200, Math.max(0.5, Math.round(parsed * 10) / 10));
      this.roadmapService.updateEditableMilestone(index, {
        estimated_effort_minutes: Math.round(clampedHours * 60),
      });
    }
  }

  onTitleChange(index: number, title: string): void {
    this.roadmapService.updateEditableMilestone(index, { title });
  }

  onDescriptionChange(index: number, description: string): void {
    this.roadmapService.updateEditableMilestone(index, { description });
  }

  onMoveMilestone(index: number, direction: 'UP' | 'DOWN'): void {
    this.roadmapService.moveEditableMilestone(index, direction);
  }

  onRemoveMilestone(index: number): void {
    this.roadmapService.removeEditableMilestone(index);
  }

  onAddMilestone(phaseGroup?: EditableMilestonePhaseGroup): void {
    const nextNum = this.editableMilestones().length + 1;
    this.roadmapService.addEditableMilestone(
      `Cột mốc #${nextNum}: Chuyên đề học tập mới`,
      'Nắm vững lý thuyết trọng tâm và hoàn thành bài tập thực hành.',
      phaseGroup
        ? {
            estimated_effort_minutes: 120,
            phase_name:
              phaseGroup.phaseOrder === UNASSIGNED_PHASE_ORDER ? null : phaseGroup.phaseName,
            phase_order:
              phaseGroup.phaseOrder === UNASSIGNED_PHASE_ORDER ? null : phaseGroup.phaseOrder,
          }
        : { estimated_effort_minutes: 120 }
    );
  }

  onGenerateMilestones(): void {
    const ctx = this.additionalContext().trim();
    this.generateMilestones.emit(ctx || undefined);
  }

  onExpandDepthToCommitment(): void {
    const targetHours = this.targetCapacityHours();
    this.generateMilestones.emit(
      `Mở rộng chiều sâu lộ trình theo cam kết Bước 1 (~${targetHours}h): bổ sung thêm cột mốc thực hành, bài tập áp dụng và dự án thực tế tương xứng mục tiêu (chỉ mở rộng nội dung có giá trị học thuật, không thêm nội dung thừa).`
    );
  }

  onSaveMilestones(): void {
    this.saveMilestones.emit(this.editableMilestones());
  }

  onApproveMilestones(): void {
    this.approveMilestones.emit();
  }

  onApproveFitCapacity(confirmedVersion: number): void {
    this.approveFitCapacity.emit(confirmedVersion);
  }

  onRegenerateFitCapacity(): void {
    this.regenerateFitCapacity.emit();
  }

  onBack(): void {
    this.backToStep2.emit();
  }
}
