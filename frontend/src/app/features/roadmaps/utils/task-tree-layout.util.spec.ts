import { describe, it, expect } from 'vitest';
import {
  EditableProposedTaskItem,
  MilestoneResponse,
  ProposalTaskBlockView,
  ScheduleProposalResponse,
  TaskTreeFilterState,
  extractTaskBlocksMap,
  formatCompactDate,
  formatTaskScheduleSummary,
} from '../models/roadmap.model';
import {
  UNASSIGNED_MILESTONE_ID,
  buildBilateralBranchCurves,
  buildBilateralRoadmapTree,
  buildInitialExpandedMilestoneIds,
} from './task-tree-layout.util';

const DEFAULT_FILTER: TaskTreeFilterState = {
  query: '',
  taskType: 'ALL',
  onlyUnscheduled: false,
};

function makeMilestone(overrides: Partial<MilestoneResponse> & { id: string; sequence_order: number; title: string }): MilestoneResponse {
  return {
    roadmap_id: 'rm-1',
    description: '',
    estimated_effort_minutes: 120,
    status: 'APPROVED',
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    ...overrides,
  };
}

function makeTask(overrides: Partial<EditableProposedTaskItem> & { title: string }): EditableProposedTaskItem {
  return {
    task_id: null,
    milestone_id: null,
    milestone_sequence_order: 1,
    task_type: 'PRACTICE',
    estimated_minutes: 60,
    scheduled_date: '2026-11-30',
    scheduled_start: '19:00',
    scheduled_end: '20:00',
    prerequisite_ids: [],
    learning_resources: [],
    ...overrides,
  };
}

describe('task-tree-layout.util & multi-day schedule formatters', () => {
  it('nhóm chính xác 4 cấp Phase -> Milestone -> Left/Right Tasks với thứ tự xen kẽ trái/phải', () => {
    const milestones: MilestoneResponse[] = [
      makeMilestone({
        id: 'ms-1',
        sequence_order: 1,
        phase_order: 1,
        phase_name: 'Nền tảng',
        title: 'HTTP & RESTful API',
      }),
      makeMilestone({
        id: 'ms-2',
        sequence_order: 2,
        phase_order: 2,
        phase_name: 'Kiến trúc & Hiệu năng',
        title: 'Caching & Redis',
      }),
    ];

    const tasks: EditableProposedTaskItem[] = [
      makeTask({ task_id: 't-1', milestone_id: 'ms-1', title: 'Task 1', estimated_minutes: 60 }),
      makeTask({ task_id: 't-2', milestone_id: 'ms-1', title: 'Task 2', estimated_minutes: 90 }),
      makeTask({ task_id: 't-3', milestone_id: 'ms-1', title: 'Task 3', estimated_minutes: 30 }),
      makeTask({ task_id: 't-4', milestone_id: 'ms-2', title: 'Task 4', estimated_minutes: 60 }),
    ];

    const expanded = buildInitialExpandedMilestoneIds(milestones, tasks);
    expect(expanded.has('ms-1')).toBe(true);
    expect(expanded.has('ms-2')).toBe(true);

    const phases = buildBilateralRoadmapTree(
      milestones,
      tasks,
      expanded,
      DEFAULT_FILTER,
      new Map()
    );

    expect(phases.length).toBe(2);
    expect(phases[0].showPhaseHeader).toBe(true);
    expect(phases[0].phaseName).toBe('Nền tảng');
    expect(phases[0].totalHours).toBe(3);

    const m1 = phases[0].milestones[0];
    expect(m1.leftTasks.map(t => t.id)).toEqual(['t-1', 't-3']);
    expect(m1.rightTasks.map(t => t.id)).toEqual(['t-2']);
    expect(m1.allVisibleTasks[0].taskIndex).toBe(0);
    expect(m1.allVisibleTasks[0].side).toBe('left');
    expect(m1.curves.length).toBe(3);

    expect(phases[1].phaseName).toBe('Kiến trúc & Hiệu năng');
    expect(phases[1].milestones[0].leftTasks.map(t => t.id)).toEqual(['t-4']);
  });

  it('hỗ trợ fallback 3 cấp khi không có phase_name và gắn nhiệm vụ mồ côi vào nhóm unassigned', () => {
    const milestones: MilestoneResponse[] = [
      makeMilestone({ id: 'ms-1', sequence_order: 1, title: 'Cột mốc 1' }),
    ];
    const tasks: EditableProposedTaskItem[] = [
      makeTask({ task_id: 't-1', milestone_id: 'ms-1', title: 'Thuộc M1' }),
      makeTask({
        task_id: 't-orphan',
        milestone_id: 'ms-unknown',
        milestone_sequence_order: 99,
        title: 'Nhiệm vụ mồ côi',
      }),
    ];

    const expanded = buildInitialExpandedMilestoneIds(milestones, tasks);
    expect(expanded.has('ms-1')).toBe(true);
    expect(expanded.has(UNASSIGNED_MILESTONE_ID)).toBe(true);

    const phases = buildBilateralRoadmapTree(
      milestones,
      tasks,
      expanded,
      DEFAULT_FILTER,
      new Map()
    );

    expect(phases.length).toBe(1);
    expect(phases[0].showPhaseHeader).toBe(false);
    expect(phases[0].milestones.length).toBe(2);
    expect(phases[0].milestones[1].id).toBe(UNASSIGNED_MILESTONE_ID);
    expect(phases[0].milestones[1].allVisibleTasks[0].id).toBe('t-orphan');
  });

  it('mở tất cả khi <= 12 nhiệm vụ và chỉ mở cột mốc đầu tiên khi có 14 cột mốc / 180 nhiệm vụ', () => {
    const milestones: MilestoneResponse[] = Array.from({ length: 14 }, (_, i) =>
      makeMilestone({
        id: `ms-${i + 1}`,
        sequence_order: i + 1,
        phase_order: Math.floor(i / 4) + 1,
        phase_name: `Giai đoạn ${Math.floor(i / 4) + 1}`,
        title: `Cột mốc ${i + 1}`,
      })
    );

    const tasks: EditableProposedTaskItem[] = Array.from({ length: 180 }, (_, i) =>
      makeTask({
        task_id: `task-${i + 1}`,
        milestone_id: `ms-${(i % 14) + 1}`,
        milestone_sequence_order: (i % 14) + 1,
        title: `Nhiệm vụ #${i + 1}`,
      })
    );

    const expanded = buildInitialExpandedMilestoneIds(milestones, tasks);
    expect(expanded.size).toBe(1);
    expect(expanded.has('ms-1')).toBe(true);

    const phases = buildBilateralRoadmapTree(
      milestones,
      tasks,
      expanded,
      DEFAULT_FILTER,
      new Map()
    );
    const expandedNodes = phases.flatMap(p => p.milestones).filter(m => m.isExpanded);
    expect(expandedNodes.length).toBe(1);
    expect(expandedNodes[0].id).toBe('ms-1');
    // taskIndex 0 is inside ms-1 so proposed-task-card-0 renders immediately
    expect(expandedNodes[0].allVisibleTasks.some(t => t.taskIndex === 0)).toBe(true);
  });

  it('tự động mở rộng cột mốc khớp bộ lọc/tìm kiếm và ẩn các nhánh rỗng', () => {
    const milestones: MilestoneResponse[] = [
      makeMilestone({ id: 'ms-1', sequence_order: 1, phase_order: 1, phase_name: 'P1', title: 'Nền tảng' }),
      makeMilestone({ id: 'ms-2', sequence_order: 2, phase_order: 2, phase_name: 'P2', title: 'Triển khai' }),
    ];
    const tasks: EditableProposedTaskItem[] = [
      makeTask({ task_id: 't-1', milestone_id: 'ms-1', title: 'Học HTML', task_type: 'THEORY' }),
      makeTask({ task_id: 't-2', milestone_id: 'ms-2', title: 'Cấu hình Docker', task_type: 'PROJECT' }),
    ];

    // Both collapsed initially
    const collapsed = new Set<string>();
    const filtered = buildBilateralRoadmapTree(
      milestones,
      tasks,
      collapsed,
      { query: 'Docker', taskType: 'ALL', onlyUnscheduled: false },
      new Map()
    );

    expect(filtered.length).toBe(1);
    expect(filtered[0].phaseName).toBe('P2');
    expect(filtered[0].milestones.length).toBe(1);
    expect(filtered[0].milestones[0].id).toBe('ms-2');
    expect(filtered[0].milestones[0].isExpanded).toBe(true);
    expect(filtered[0].milestones[0].allVisibleTasks.map(t => t.id)).toEqual(['t-2']);
  });

  it('sinh đúng số lượng đường cong SVG cubic Bezier cho cả nhánh trái và phải', () => {
    const curves = buildBilateralBranchCurves(3, 2, 44, 12, 6, 120);
    expect(curves.length).toBe(5);
    expect(curves.filter(c => c.side === 'left').length).toBe(3);
    expect(curves.filter(c => c.side === 'right').length).toBe(2);

    for (const c of curves) {
      expect(c.path).toMatch(/^M \d+ [\d.]+ C \d+ [\d.]+, \d+ [\d.]+, \d+ [\d.]+$/);
    }
    // Check vertical centers: row 0 = 22, row 1 = 78, row 2 = 134
    expect(curves[0].targetY).toBe(22);
    expect(curves[1].targetY).toBe(78);
    expect(curves[2].targetY).toBe(134);
  });

  it('định dạng đúng lịch học 1 phiên, nhiều phiên xuyên ngày và không bịa 19:00–20:00 khi null', () => {
    expect(formatCompactDate('2026-11-30')).toBe('30/11');

    const proposal = {
      id: 'p-1',
      roadmap_id: 'rm-1',
      user_id: 'u-1',
      status: 'DRAFT',
      is_valid: true,
      has_soft_overflow: false,
      judge_status: 'PASSED',
      is_partial_schedule: false,
      feasibility_verdict: 'VERIFIED_FEASIBLE',
      schedule_completeness_status: 'FULL',
      scheduled_tasks_count: 2,
      unscheduled_tasks_count: 0,
      schedule_blocks: [
        {
          task_id: 't-multi',
          sequence_in_task: 2,
          block_date: '2026-12-01',
          scheduled_start: '2026-12-01T19:00:00+07:00',
          scheduled_end: '2026-12-01T20:00:00+07:00',
          scheduled_duration_minutes: 60,
        },
        {
          task_id: 't-multi',
          sequence_in_task: 1,
          block_date: '2026-11-30',
          scheduled_start: '2026-11-30T20:30:00+07:00',
          scheduled_end: '2026-11-30T21:30:00+07:00',
          scheduled_duration_minutes: 60,
        },
        {
          task_id: 't-single',
          sequence_in_task: 1,
          block_date: '2026-11-30',
          scheduled_start: '2026-11-30T19:00:00+07:00',
          scheduled_end: '2026-11-30T20:30:00+07:00',
          scheduled_duration_minutes: 90,
        },
      ],
      created_at: '2026-11-29T00:00:00Z',
      updated_at: '2026-11-29T00:00:00Z',
    } as ScheduleProposalResponse;

    const blocksMap = extractTaskBlocksMap(proposal);

    // Multi-day blocks: sorted by sequence_in_task and never produces broken "20:30 – 20:00"
    const multiTask = makeTask({
      task_id: 't-multi',
      title: 'Bài tập lớn',
      estimated_minutes: 120,
      scheduled_date: '2026-11-30',
      scheduled_start: '20:30',
      scheduled_end: '20:00',
    });
    const multiSummary = formatTaskScheduleSummary(multiTask, blocksMap.get('t-multi'));
    expect(multiSummary).toBe('2 phiên: 30/11 20:30–21:30 · 01/12 19:00–20:00');
    expect(multiSummary).not.toContain('20:30–20:00');

    // Single block
    const singleTask = makeTask({ task_id: 't-single', title: 'Đọc tài liệu', estimated_minutes: 90 });
    expect(formatTaskScheduleSummary(singleTask, blocksMap.get('t-single'))).toBe(
      '30/11 · 19:00–20:30'
    );

    // Fallback without blocks when start >= end (cross-midnight bug guard)
    const brokenFallback = formatTaskScheduleSummary(multiTask, []);
    expect(brokenFallback).toBe('30/11 · 120 phút');
    expect(brokenFallback).not.toContain('20:30–20:00');

    // Null start/end must NEVER fabricate 19:00–20:00
    const nullTimesTask = makeTask({
      task_id: 't-null',
      title: 'Chưa có khung giờ',
      scheduled_date: '2026-12-05',
      scheduled_start: null,
      scheduled_end: null,
    });
    const nullSummary = formatTaskScheduleSummary(nullTimesTask, [] as ProposalTaskBlockView[]);
    expect(nullSummary).toBe('05/12 · Chưa có khung giờ');
    expect(nullSummary).not.toContain('19:00');
    expect(nullSummary).not.toContain('20:00');

    // Unscheduled task
    const unschedTask = makeTask({
      task_id: 't-unsched',
      title: 'Chưa xếp',
      scheduled_date: null,
      scheduled_start: null,
      scheduled_end: null,
      unscheduled_reason: 'OVER_CAPACITY',
    });
    expect(formatTaskScheduleSummary(unschedTask)).toBe('Chưa xếp lịch');
  });
});
