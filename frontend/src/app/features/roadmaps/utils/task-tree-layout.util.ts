import {
  EditableProposedTaskItem,
  MilestoneResponse,
  MilestoneUpsertItemSchema,
  ProposalTaskBlockView,
  TaskTreeCurve,
  TaskTreeFilterState,
  TaskTreeMilestoneNode,
  TaskTreePhaseGroup,
  TaskTreeTaskLeaf,
  formatTaskScheduleSummary,
} from '../models/roadmap.model';
import { normalizeTaskResources } from '../../../shared/components/task-resource-list/task-resource.utils';

export type MilestoneLike = MilestoneResponse | MilestoneUpsertItemSchema;

export const UNASSIGNED_MILESTONE_ID = 'unassigned';
export const DEFAULT_TASK_ROW_HEIGHT = 44;
export const DEFAULT_TASK_ROW_GAP = 12;
export const DEFAULT_SPINE_GUTTER_WIDTH = 120;
export const DEFAULT_TRUNK_ORIGIN_Y = 6;
export const AUTO_EXPAND_ALL_TASK_THRESHOLD = 12;

export interface BilateralCurvePoint {
  readonly id: string;
  readonly side: 'left' | 'right';
  readonly sideIndex: number;
  readonly path: string;
  readonly targetY: number;
}

export function resolveMilestoneKey(milestone: MilestoneLike, index: number): string {
  if ('id' in milestone && milestone.id) {
    return String(milestone.id);
  }
  if ('milestone_id' in milestone && milestone.milestone_id) {
    return String(milestone.milestone_id);
  }
  const seq = typeof milestone.sequence_order === 'number' ? milestone.sequence_order : index + 1;
  return `ms-seq-${seq}-${index}`;
}

export function resolveTaskLeafId(task: EditableProposedTaskItem, taskIndex: number): string {
  const id = task.task_id?.trim();
  return id && id.length > 0 ? id : `task-idx-${taskIndex}`;
}

function roundHours(totalMinutes: number): number {
  return Math.round((totalMinutes / 60) * 10) / 10;
}

interface NormalizedMilestoneBucket {
  readonly key: string;
  readonly milestoneId: string | null;
  readonly sequenceOrder: number;
  readonly title: string;
  readonly description: string;
  readonly learningOutcomes: readonly string[];
  readonly completionCriteria: string | null;
  readonly phaseOrder: number;
  readonly phaseName: string | null;
  readonly tasks: Array<{ task: EditableProposedTaskItem; taskIndex: number }>;
}

function groupTasksIntoMilestoneBuckets(
  milestones: readonly MilestoneLike[],
  tasks: readonly EditableProposedTaskItem[]
): NormalizedMilestoneBucket[] {
  if (milestones.length === 0) {
    if (tasks.length === 0) {
      return [];
    }
    return [
      {
        key: UNASSIGNED_MILESTONE_ID,
        milestoneId: null,
        sequenceOrder: 1,
        title: 'Chặng kiến thức chung',
        description: '',
        learningOutcomes: [],
        completionCriteria: null,
        phaseOrder: 1,
        phaseName: null,
        tasks: tasks.map((task, taskIndex) => ({ task, taskIndex })),
      },
    ];
  }

  const buckets: NormalizedMilestoneBucket[] = milestones.map((m, idx) => {
    const key = resolveMilestoneKey(m, idx);
    const milestoneId =
      'id' in m && m.id
        ? String(m.id)
        : 'milestone_id' in m && m.milestone_id
          ? String(m.milestone_id)
          : null;
    const phaseName = m.phase_name?.trim() || null;
    const phaseOrder =
      typeof m.phase_order === 'number' && m.phase_order >= 1 ? m.phase_order : 0;

    return {
      key,
      milestoneId,
      sequenceOrder: typeof m.sequence_order === 'number' ? m.sequence_order : idx + 1,
      title: m.title?.trim() || `Cột mốc #${idx + 1}`,
      description: m.description ?? '',
      learningOutcomes: Array.isArray(m.learning_outcomes) ? m.learning_outcomes : [],
      completionCriteria: m.completion_criteria ?? null,
      phaseOrder,
      phaseName,
      tasks: [],
    };
  });

  const bucketById = new Map<string, NormalizedMilestoneBucket>();
  const bucketBySeq = new Map<number, NormalizedMilestoneBucket>();
  for (const b of buckets) {
    if (b.milestoneId) {
      bucketById.set(b.milestoneId, b);
    }
    if (!bucketBySeq.has(b.sequenceOrder)) {
      bucketBySeq.set(b.sequenceOrder, b);
    }
  }

  const orphans: Array<{ task: EditableProposedTaskItem; taskIndex: number }> = [];

  tasks.forEach((task, taskIndex) => {
    const mid = task.milestone_id ? String(task.milestone_id) : null;
    if (mid && bucketById.has(mid)) {
      bucketById.get(mid)!.tasks.push({ task, taskIndex });
      return;
    }
    if (!mid && typeof task.milestone_sequence_order === 'number') {
      const bySeq = bucketBySeq.get(task.milestone_sequence_order);
      if (bySeq) {
        bySeq.tasks.push({ task, taskIndex });
        return;
      }
    }
    orphans.push({ task, taskIndex });
  });

  if (orphans.length > 0) {
    buckets.push({
      key: UNASSIGNED_MILESTONE_ID,
      milestoneId: null,
      sequenceOrder: buckets.length + 1,
      title: 'Nhiệm vụ chưa gắn cột mốc',
      description: '',
      learningOutcomes: [],
      completionCriteria: null,
      phaseOrder: 9999,
      phaseName: null,
      tasks: orphans,
    });
  }

  return buckets;
}

export function buildInitialExpandedMilestoneIds(
  milestones: readonly MilestoneLike[],
  tasks: readonly EditableProposedTaskItem[]
): Set<string> {
  const buckets = groupTasksIntoMilestoneBuckets(milestones, tasks);
  if (buckets.length === 0) {
    return new Set<string>();
  }

  if (tasks.length <= AUTO_EXPAND_ALL_TASK_THRESHOLD) {
    return new Set<string>(buckets.map(b => b.key));
  }

  // Always expand the milestone containing taskIndex 0 (so proposed-task-card-0 renders immediately),
  // falling back to the first non-empty milestone.
  const bucketWithFirstTask = buckets.find(b => b.tasks.some(t => t.taskIndex === 0));
  if (bucketWithFirstTask) {
    return new Set<string>([bucketWithFirstTask.key]);
  }
  const firstWithTasks = buckets.find(b => b.tasks.length > 0) ?? buckets[0];
  return new Set<string>([firstWithTasks.key]);
}

export function buildBilateralBranchCurves(
  leftCount: number,
  rightCount: number,
  rowHeight = DEFAULT_TASK_ROW_HEIGHT,
  rowGap = DEFAULT_TASK_ROW_GAP,
  trunkY = DEFAULT_TRUNK_ORIGIN_Y,
  spineWidth = DEFAULT_SPINE_GUTTER_WIDTH
): BilateralCurvePoint[] {
  const curves: BilateralCurvePoint[] = [];
  const centerX = spineWidth / 2;

  for (let i = 0; i < leftCount; i += 1) {
    const targetY = i * (rowHeight + rowGap) + rowHeight / 2;
    const originY = i < 3 ? trunkY : Math.max(trunkY, targetY - (rowHeight + rowGap) * 2.2);
    const cp1X = Math.round(centerX * 0.62);
    const cp2X = Math.round(centerX * 0.36);
    curves.push({
      id: `left-${i}`,
      side: 'left',
      sideIndex: i,
      targetY,
      path: `M ${centerX} ${originY} C ${cp1X} ${originY}, ${cp2X} ${targetY}, 0 ${targetY}`,
    });
  }

  for (let i = 0; i < rightCount; i += 1) {
    const targetY = i * (rowHeight + rowGap) + rowHeight / 2;
    const originY = i < 3 ? trunkY : Math.max(trunkY, targetY - (rowHeight + rowGap) * 2.2);
    const cp1X = Math.round(centerX + (spineWidth - centerX) * 0.38);
    const cp2X = Math.round(centerX + (spineWidth - centerX) * 0.64);
    curves.push({
      id: `right-${i}`,
      side: 'right',
      sideIndex: i,
      targetY,
      path: `M ${centerX} ${originY} C ${cp1X} ${originY}, ${cp2X} ${targetY}, ${spineWidth} ${targetY}`,
    });
  }

  return curves;
}

export function isTreeFilterActive(filter: TaskTreeFilterState): boolean {
  return (
    filter.query.trim().length > 0 ||
    (filter.taskType !== 'ALL' && filter.taskType.trim().length > 0) ||
    filter.onlyUnscheduled
  );
}

export function buildBilateralRoadmapTree(
  milestones: readonly MilestoneLike[],
  tasks: readonly EditableProposedTaskItem[],
  expandedMilestoneIds: ReadonlySet<string>,
  filter: TaskTreeFilterState,
  taskBlocksByTaskId: ReadonlyMap<string, readonly ProposalTaskBlockView[]>,
  softOverflowTaskIds: ReadonlySet<string> = new Set<string>(),
  unscheduledTaskIds: ReadonlySet<string> = new Set<string>(),
  selectedTaskId: string | null = null,
  overflowMinutesByKey?: ReadonlyMap<string, number>
): TaskTreePhaseGroup[] {
  const buckets = groupTasksIntoMilestoneBuckets(milestones, tasks);
  if (buckets.length === 0) {
    return [];
  }

  const normalizedQuery = filter.query.trim().toLowerCase();
  const normalizedType = filter.taskType === 'ALL' ? 'ALL' : filter.taskType.trim().toUpperCase();
  const filtering = isTreeFilterActive(filter);

  // Resolve prerequisite & dependent sets for the selected task
  const selectedPrereqIds = new Set<string>();
  let selectedCanonicalTaskId: string | null = null;
  if (selectedTaskId) {
    for (let idx = 0; idx < tasks.length; idx += 1) {
      const t = tasks[idx];
      const leafId = resolveTaskLeafId(t, idx);
      if (leafId === selectedTaskId || (t.task_id && t.task_id === selectedTaskId)) {
        selectedCanonicalTaskId = t.task_id ?? leafId;
        for (const p of t.prerequisite_ids ?? []) {
          selectedPrereqIds.add(String(p));
        }
        break;
      }
    }
  }

  const milestoneNodes: TaskTreeMilestoneNode[] = [];

  for (const bucket of buckets) {
    const milestoneMatchesQuery =
      normalizedQuery.length > 0 &&
      (bucket.title.toLowerCase().includes(normalizedQuery) ||
        (bucket.phaseName?.toLowerCase().includes(normalizedQuery) ?? false));

    let totalMinutes = 0;
    let unscheduledCount = 0;
    let softOverflowCount = 0;

    const visibleEntries: Array<{
      task: EditableProposedTaskItem;
      taskIndex: number;
      leafId: string;
      blocks: readonly ProposalTaskBlockView[];
      hasSoftOverflow: boolean;
      overflowMinutes: number;
      isUnscheduled: boolean;
    }> = [];

    for (const entry of bucket.tasks) {
      const { task, taskIndex } = entry;
      const leafId = resolveTaskLeafId(task, taskIndex);
      const blocks =
        (task.task_id ? taskBlocksByTaskId.get(task.task_id) : undefined) ??
        taskBlocksByTaskId.get(leafId) ??
        [];

      const hasSoftOverflow =
        softOverflowTaskIds.has(leafId) ||
        (Boolean(task.task_id) && softOverflowTaskIds.has(String(task.task_id))) ||
        softOverflowTaskIds.has(`idx:${taskIndex}`);
      const overflowMinutes =
        overflowMinutesByKey?.get(leafId) ??
        (task.task_id ? overflowMinutesByKey?.get(String(task.task_id)) : undefined) ??
        overflowMinutesByKey?.get(`idx:${taskIndex}`) ??
        0;
      const isUnscheduled =
        Boolean(task.unscheduled_reason) ||
        !task.scheduled_date?.trim() ||
        unscheduledTaskIds.has(leafId) ||
        (Boolean(task.task_id) && unscheduledTaskIds.has(String(task.task_id)));

      totalMinutes += Number(task.estimated_minutes) || 0;
      if (isUnscheduled) unscheduledCount += 1;
      if (hasSoftOverflow) softOverflowCount += 1;

      const taskType = (task.task_type || 'PRACTICE').toUpperCase();
      const matchesType = normalizedType === 'ALL' || taskType === normalizedType;
      const matchesUnscheduled = !filter.onlyUnscheduled || isUnscheduled;
      const matchesQuery =
        normalizedQuery.length === 0 ||
        milestoneMatchesQuery ||
        task.title.toLowerCase().includes(normalizedQuery) ||
        (task.description?.toLowerCase().includes(normalizedQuery) ?? false) ||
        (task.learning_objective?.toLowerCase().includes(normalizedQuery) ?? false);

      if (matchesType && matchesUnscheduled && matchesQuery) {
        visibleEntries.push({
          task,
          taskIndex,
          leafId,
          blocks,
          hasSoftOverflow,
          overflowMinutes,
          isUnscheduled,
        });
      }
    }

    if (filtering && visibleEntries.length === 0) {
      continue;
    }

    const leftTasks: TaskTreeTaskLeaf[] = [];
    const rightTasks: TaskTreeTaskLeaf[] = [];
    const allVisibleTasks: TaskTreeTaskLeaf[] = [];

    visibleEntries.forEach((entry, visibleIdx) => {
      const side: 'left' | 'right' = visibleIdx % 2 === 0 ? 'left' : 'right';
      const { task, taskIndex, leafId, blocks, hasSoftOverflow, overflowMinutes, isUnscheduled } =
        entry;
      const isSelected =
        selectedTaskId !== null &&
        (leafId === selectedTaskId || (Boolean(task.task_id) && task.task_id === selectedTaskId));
      const isPrerequisiteOfSelected =
        !isSelected &&
        selectedPrereqIds.size > 0 &&
        (selectedPrereqIds.has(leafId) ||
          (Boolean(task.task_id) && selectedPrereqIds.has(String(task.task_id))));
      const isDependentOfSelected =
        !isSelected &&
        selectedTaskId !== null &&
        Boolean(
          task.prerequisite_ids?.some(
            p =>
              String(p) === selectedTaskId ||
              (selectedCanonicalTaskId !== null && String(p) === selectedCanonicalTaskId)
          )
        );

      const rawResources = [...(task.learning_resources ?? []), ...(task.resources ?? [])];
      const normalizedResources = normalizeTaskResources(rawResources);

      const leaf: TaskTreeTaskLeaf = {
        id: leafId,
        taskIndex,
        task,
        milestoneId: bucket.key,
        milestoneTitle: bucket.title,
        side,
        blocks,
        scheduleSummary: formatTaskScheduleSummary(task, blocks),
        hasSoftOverflow,
        overflowMinutes,
        isUnscheduled,
        isSelected,
        isPrerequisiteOfSelected,
        isDependentOfSelected,
        resourceCount: normalizedResources.length,
        resourceTitles: normalizedResources.map(r => r.title),
      };

      if (side === 'left') {
        leftTasks.push(leaf);
      } else {
        rightTasks.push(leaf);
      }
      allVisibleTasks.push(leaf);
    });

    const isExpanded = filtering ? true : expandedMilestoneIds.has(bucket.key);
    const maxRows = Math.max(leftTasks.length, rightTasks.length);
    const svgHeight =
      maxRows > 0
        ? maxRows * DEFAULT_TASK_ROW_HEIGHT + Math.max(0, maxRows - 1) * DEFAULT_TASK_ROW_GAP
        : 0;

    const rawCurves = isExpanded
      ? buildBilateralBranchCurves(
          leftTasks.length,
          rightTasks.length,
          DEFAULT_TASK_ROW_HEIGHT,
          DEFAULT_TASK_ROW_GAP,
          DEFAULT_TRUNK_ORIGIN_Y,
          DEFAULT_SPINE_GUTTER_WIDTH
        )
      : [];

    const curves: TaskTreeCurve[] = rawCurves.map(curve => {
      const leaf = curve.side === 'left' ? leftTasks[curve.sideIndex] : rightTasks[curve.sideIndex];
      return {
        id: `${bucket.key}-${curve.id}`,
        side: curve.side,
        path: curve.path,
        isHighlighted: Boolean(leaf?.isSelected),
        isPrerequisite: Boolean(leaf?.isPrerequisiteOfSelected || leaf?.isDependentOfSelected),
        hasWarning: Boolean(leaf?.hasSoftOverflow),
        isUnscheduled: Boolean(leaf?.isUnscheduled),
      };
    });

    milestoneNodes.push({
      id: bucket.key,
      milestoneId: bucket.milestoneId,
      sequenceOrder: bucket.sequenceOrder,
      title: bucket.title,
      description: bucket.description,
      learningOutcomes: bucket.learningOutcomes,
      completionCriteria: bucket.completionCriteria,
      phaseOrder: bucket.phaseOrder,
      phaseName: bucket.phaseName,
      totalMinutes,
      totalHours: roundHours(totalMinutes),
      totalTaskCount: bucket.tasks.length,
      visibleTaskCount: allVisibleTasks.length,
      unscheduledCount,
      softOverflowCount,
      isExpanded,
      leftTasks,
      rightTasks,
      allVisibleTasks,
      curves,
      svgHeight,
    });
  }

  if (milestoneNodes.length === 0) {
    return [];
  }

  const hasNamedPhases = milestoneNodes.some(m => Boolean(m.phaseName?.trim()));
  if (!hasNamedPhases) {
    const totalMinutes = milestoneNodes.reduce((sum, m) => sum + m.totalMinutes, 0);
    const totalTaskCount = milestoneNodes.reduce((sum, m) => sum + m.visibleTaskCount, 0);
    return [
      {
        key: 'phase-default',
        phaseOrder: 1,
        phaseName: 'Lộ trình học tập',
        showPhaseHeader: false,
        totalMinutes,
        totalHours: roundHours(totalMinutes),
        totalTaskCount,
        milestones: milestoneNodes,
      },
    ];
  }

  const phaseMap = new Map<
    string,
    {
      phaseOrder: number;
      phaseName: string;
      milestones: TaskTreeMilestoneNode[];
    }
  >();

  let nextFallbackOrder = 1;
  for (const ms of milestoneNodes) {
    const isNamed = Boolean(ms.phaseName?.trim());
    const phaseName = ms.phaseName?.trim() || 'Các cột mốc khác';
    const phaseOrder =
      ms.phaseOrder >= 1 ? ms.phaseOrder : isNamed ? nextFallbackOrder : 9999;
    if (isNamed) {
      nextFallbackOrder = Math.max(nextFallbackOrder, phaseOrder + 1);
    }
    const key = `${phaseOrder}::${phaseName.toLowerCase()}`;
    const existing = phaseMap.get(key);
    if (existing) {
      existing.milestones.push(ms);
    } else {
      phaseMap.set(key, {
        phaseOrder,
        phaseName,
        milestones: [ms],
      });
    }
  }

  return Array.from(phaseMap.entries())
    .map(([key, bucket]) => {
      const totalMinutes = bucket.milestones.reduce((sum, m) => sum + m.totalMinutes, 0);
      const totalTaskCount = bucket.milestones.reduce((sum, m) => sum + m.visibleTaskCount, 0);
      return {
        key,
        phaseOrder: bucket.phaseOrder,
        phaseName: bucket.phaseName,
        showPhaseHeader: true,
        totalMinutes,
        totalHours: roundHours(totalMinutes),
        totalTaskCount,
        milestones: bucket.milestones,
      };
    })
    .sort((a, b) => a.phaseOrder - b.phaseOrder);
}
