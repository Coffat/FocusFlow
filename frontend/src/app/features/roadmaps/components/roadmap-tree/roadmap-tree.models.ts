import type {
  LearningResourceSchema,
  MilestoneResponse,
  ProposedTaskItemSchema,
  ScheduledTaskResponse,
} from '../../models/roadmap.model';
import type { components } from '../../../../core/api/schema';
import { formatSessionRange, formatSplitSessions, resolveTaskSessions } from '../../utils/task-sessions';

export type RoadmapTreeMode = 'official' | 'draft';

export type RoadmapTreeTaskStatus =
  | 'COMPLETED'
  | 'IN_PROGRESS'
  | 'OVERDUE'
  | 'PENDING'
  | 'UNSCHEDULED'
  | 'DRAFT';

export type RoadmapTreeProveStatus = 'PASSED' | 'NEEDS_REVIEW' | null;

export interface RoadmapTreeProveSummary {
  readonly status?: string | null;
  readonly score?: number | null;
}

export interface RoadmapTreeTaskNode {
  readonly id: string;
  readonly milestoneId: string;
  readonly title: string;
  readonly description: string | null;
  readonly estimatedMinutes: number;
  readonly status: RoadmapTreeTaskStatus;
  readonly statusLabel: string;
  readonly taskType?: string | null;
  readonly taskTypeLabel?: string | null;
  readonly scheduledDate?: string | null;
  readonly scheduledStart?: string | null;
  readonly scheduledEnd?: string | null;
  /** Every session of a task split over several blocks; null when it is a single session. */
  readonly splitSessionsLabel?: string | null;
  readonly learningObjective?: string | null;
  readonly completionCriteria?: string | null;
  readonly learningResources: readonly LearningResourceSchema[];
  readonly unscheduledReason?: string | null;
  readonly prerequisiteIds: readonly string[];
  readonly draftIndex?: number;
}

export interface RoadmapTreeMilestoneNode {
  readonly id: string;
  readonly milestone: MilestoneResponse;
  readonly tasks: readonly RoadmapTreeTaskNode[];
  readonly completedTaskCount: number;
  readonly totalTaskCount: number;
  readonly statusLabel: string;
  readonly proveStatus?: RoadmapTreeProveStatus;
  readonly proveScore?: number | null;
}

export type RoadmapTreeDetailTarget =
  | { readonly kind: 'milestone'; readonly id: string }
  | { readonly kind: 'task'; readonly milestoneId: string; readonly taskId: string }
  | null;

export type RoadmapNodePreviewPayload =
  | { readonly kind: 'milestone'; readonly node: RoadmapTreeMilestoneNode }
  | {
      readonly kind: 'task';
      readonly milestone: RoadmapTreeMilestoneNode;
      readonly task: RoadmapTreeTaskNode;
    };

export function getTreeMilestoneStatusLabel(status: string | null | undefined): string {
  switch (status) {
    case 'COMPLETED':
      return 'Đã hoàn thành';
    case 'IN_PROGRESS':
      return 'Đang học';
    case 'APPROVED':
      return 'Đã duyệt';
    case 'PENDING':
    default:
      return 'Chờ duyệt';
  }
}

export function getTreeTaskStatusLabel(status: RoadmapTreeTaskStatus): string {
  switch (status) {
    case 'COMPLETED':
      return 'Đã hoàn thành';
    case 'IN_PROGRESS':
      return 'Đang học';
    case 'OVERDUE':
      return 'Quá hạn';
    case 'UNSCHEDULED':
      return 'Chưa xếp lịch';
    case 'DRAFT':
      return 'Bản nháp';
    case 'PENDING':
    default:
      return 'Chưa học';
  }
}

export function getTreeTaskTypeLabel(taskType: string | null | undefined): string | null {
  if (!taskType) {
    return null;
  }
  switch (taskType) {
    case 'THEORY':
      return 'Lý thuyết';
    case 'PRACTICE':
      return 'Thực hành';
    case 'REVIEW':
      return 'Ôn tập';
    case 'PROJECT':
      return 'Dự án';
    default:
      return 'Thực hành';
  }
}

export function extractTimeLabel(raw: string | null | undefined): string | null {
  if (!raw || !raw.trim()) {
    return null;
  }
  const trimmed = raw.trim();
  const isoMatch = trimmed.match(/T(\d{2}:\d{2})/);
  if (isoMatch) {
    return isoMatch[1];
  }
  const hhmmMatch = trimmed.match(/^(\d{2}:\d{2})/);
  if (hhmmMatch) {
    return hhmmMatch[1];
  }
  return trimmed;
}

export function formatTreeTimeRange(
  start: string | null | undefined,
  end: string | null | undefined,
): string | null {
  const startLabel = extractTimeLabel(start);
  const endLabel = extractTimeLabel(end);
  if (startLabel && endLabel) {
    return formatSessionRange(start, end) ?? `${startLabel} – ${endLabel}`;
  }
  return startLabel ?? endLabel ?? null;
}

function normalizeOfficialTaskStatus(rawStatus: string | null | undefined): RoadmapTreeTaskStatus {
  switch (rawStatus) {
    case 'COMPLETED':
      return 'COMPLETED';
    case 'IN_PROGRESS':
      return 'IN_PROGRESS';
    case 'OVERDUE':
      return 'OVERDUE';
    case 'UNSCHEDULED':
      return 'UNSCHEDULED';
    case 'PENDING':
    default:
      return 'PENDING';
  }
}

function normalizeProveStatus(rawStatus: string | null | undefined): RoadmapTreeProveStatus {
  if (rawStatus === 'PASSED') {
    return 'PASSED';
  }
  if (rawStatus === 'NEEDS_REVIEW') {
    return 'NEEDS_REVIEW';
  }
  return null;
}

export function buildOfficialTreeMilestones(
  milestones: readonly MilestoneResponse[],
  scheduledTasks: readonly ScheduledTaskResponse[],
  proveByMilestoneId?: Readonly<Record<string, RoadmapTreeProveSummary | null | undefined>>,
): RoadmapTreeMilestoneNode[] {
  const sortedMilestones = [...milestones].sort((a, b) => a.sequence_order - b.sequence_order);
  if (sortedMilestones.length === 0) {
    return [];
  }

  const tasksByMilestoneId = new Map<string, RoadmapTreeTaskNode[]>(
    sortedMilestones.map(m => [m.id, []]),
  );
  const firstMilestoneId = sortedMilestones[0].id;

  for (const task of scheduledTasks) {
    const targetMilestoneId = tasksByMilestoneId.has(task.milestone_id)
      ? task.milestone_id
      : firstMilestoneId;
    const status = normalizeOfficialTaskStatus(task.status);
    const node: RoadmapTreeTaskNode = {
      id: task.task_id,
      milestoneId: targetMilestoneId,
      title: task.title,
      description: task.description ?? null,
      estimatedMinutes: task.estimated_minutes,
      status,
      statusLabel: getTreeTaskStatusLabel(status),
      taskType: null,
      taskTypeLabel: null,
      scheduledDate: task.scheduled_date ?? null,
      scheduledStart: task.scheduled_start ?? null,
      scheduledEnd: task.scheduled_end ?? null,
      learningObjective: null,
      completionCriteria: null,
      learningResources: task.learning_resources ?? [],
      unscheduledReason: null,
      prerequisiteIds: [],
    };
    tasksByMilestoneId.get(targetMilestoneId)?.push(node);
  }

  return sortedMilestones.map(milestone => {
    const tasks = tasksByMilestoneId.get(milestone.id) ?? [];
    const completedTaskCount = tasks.filter(t => t.status === 'COMPLETED').length;
    const proof = proveByMilestoneId?.[milestone.id];
    return {
      id: milestone.id,
      milestone,
      tasks,
      completedTaskCount,
      totalTaskCount: tasks.length,
      statusLabel: getTreeMilestoneStatusLabel(milestone.status),
      proveStatus: normalizeProveStatus(proof?.status),
      proveScore: proof?.score ?? null,
    };
  });
}

export function buildDraftTreeMilestones(
  milestones: readonly MilestoneResponse[],
  editableTasks: readonly ProposedTaskItemSchema[],
  scheduleBlocks: readonly components['schemas']['ProposedScheduleBlockSchema'][] = [],
): RoadmapTreeMilestoneNode[] {
  const sortedMilestones = [...milestones].sort((a, b) => a.sequence_order - b.sequence_order);
  if (sortedMilestones.length === 0) {
    return [];
  }

  const byId = new Map<string, MilestoneResponse>(sortedMilestones.map(m => [m.id, m]));
  const bySeq = new Map<number, MilestoneResponse>(
    sortedMilestones.map(m => [m.sequence_order, m]),
  );
  const firstMilestoneId = sortedMilestones[0].id;

  const grouped = new Map<string, RoadmapTreeTaskNode[]>(
    sortedMilestones.map(m => [m.id, []]),
  );
  const usedIds = new Set<string>();

  editableTasks.forEach((task, draftIndex) => {
    let targetMilestoneId = firstMilestoneId;
    if (task.milestone_id && byId.has(task.milestone_id)) {
      targetMilestoneId = task.milestone_id;
    } else if (
      !task.milestone_id &&
      typeof task.milestone_sequence_order === 'number' &&
      bySeq.has(task.milestone_sequence_order)
    ) {
      targetMilestoneId = bySeq.get(task.milestone_sequence_order)!.id;
    }

    const rawId = task.task_id?.trim() ? task.task_id.trim() : `draft-task-${draftIndex}`;
    const uniqueId = usedIds.has(rawId) ? `${rawId}-${draftIndex}` : rawId;
    usedIds.add(uniqueId);

    const status: RoadmapTreeTaskStatus = task.unscheduled_reason ? 'UNSCHEDULED' : 'DRAFT';
    const resources =
      task.learning_resources && task.learning_resources.length > 0
        ? task.learning_resources
        : (task.resources ?? []);

    const sessions = resolveTaskSessions(task, scheduleBlocks);
    const node: RoadmapTreeTaskNode = {
      id: uniqueId,
      milestoneId: targetMilestoneId,
      title: task.title,
      description: task.description ?? null,
      estimatedMinutes: task.estimated_minutes,
      status,
      statusLabel: getTreeTaskStatusLabel(status),
      taskType: task.task_type ?? 'PRACTICE',
      taskTypeLabel: getTreeTaskTypeLabel(task.task_type ?? 'PRACTICE'),
      scheduledDate: task.scheduled_date ?? null,
      scheduledStart: task.scheduled_start ?? null,
      scheduledEnd: task.scheduled_end ?? null,
      splitSessionsLabel: sessions.length > 1 ? formatSplitSessions(sessions) : null,
      learningObjective: task.learning_objective ?? null,
      completionCriteria: task.completion_criteria ?? null,
      learningResources: resources,
      unscheduledReason: task.unscheduled_reason ?? null,
      prerequisiteIds: task.prerequisite_ids ?? [],
      draftIndex,
    };

    grouped.get(targetMilestoneId)?.push(node);
  });

  return sortedMilestones.map(milestone => {
    const tasks = grouped.get(milestone.id) ?? [];
    return {
      id: milestone.id,
      milestone,
      tasks,
      completedTaskCount: 0,
      totalTaskCount: tasks.length,
      statusLabel: getTreeMilestoneStatusLabel(milestone.status),
      proveStatus: null,
      proveScore: null,
    };
  });
}
