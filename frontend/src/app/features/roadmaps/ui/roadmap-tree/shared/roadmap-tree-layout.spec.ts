import type {
  MilestoneResponse,
  ProposedTaskItemSchema,
  ScheduledTaskResponse,
} from '../../../models/roadmap.model';
import {
  MILESTONE_H,
  MILESTONE_W,
  TASK_H,
  TASK_W,
  computeRoadmapTreeLayout,
} from './roadmap-tree-layout';
import {
  RoadmapTreeMilestoneNode,
  RoadmapTreeTaskNode,
  buildDraftTreeMilestones,
  buildOfficialTreeMilestones,
} from './roadmap-tree.models';

function makeMilestone(
  overrides: Partial<MilestoneResponse> & Pick<MilestoneResponse, 'id' | 'sequence_order' | 'title'>,
): MilestoneResponse {
  return {
    roadmap_id: 'rm-1',
    description: null,
    estimated_effort_minutes: 120,
    status: 'PENDING',
    prerequisite_milestone_ids: [],
    learning_outcomes: [],
    completion_criteria: null,
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    ...overrides,
  };
}

function makeTaskNode(
  id: string,
  milestoneId: string,
  overrides?: Partial<RoadmapTreeTaskNode>,
): RoadmapTreeTaskNode {
  return {
    id,
    milestoneId,
    title: `Task ${id}`,
    description: null,
    estimatedMinutes: 60,
    status: 'PENDING',
    statusLabel: 'Chưa học',
    learningResources: [],
    prerequisiteIds: [],
    ...overrides,
  };
}

function makeTreeMilestone(
  overrides: Partial<MilestoneResponse> & Pick<MilestoneResponse, 'id' | 'sequence_order' | 'title'>,
  tasks: RoadmapTreeTaskNode[] = [],
): RoadmapTreeMilestoneNode {
  const milestone = makeMilestone(overrides);
  return {
    id: milestone.id,
    milestone,
    tasks,
    completedTaskCount: tasks.filter(t => t.status === 'COMPLETED').length,
    totalTaskCount: tasks.length,
    statusLabel: 'Chờ duyệt',
  };
}

function rectsOverlap(
  a: { x: number; y: number; width: number; height: number },
  b: { x: number; y: number; width: number; height: number },
): boolean {
  return !(
    a.x + a.width <= b.x ||
    b.x + b.width <= a.x ||
    a.y + a.height <= b.y ||
    b.y + b.height <= a.y
  );
}

describe('roadmap-tree-layout & models', () => {
  it('trả về kết quả rỗng khi danh sách cột mốc trống', () => {
    const result = computeRoadmapTreeLayout([], new Set());
    expect(result.milestoneNodes).toEqual([]);
    expect(result.taskNodes).toEqual([]);
    expect(result.edges).toEqual([]);
    expect(result.width).toBe(0);
    expect(result.height).toBe(0);
    expect(result.hadInvalidLinks).toBe(false);
    expect(result.isFallbackSequential).toBe(false);
  });

  it('tự động nối chuỗi tuần tự khi các cột mốc chưa có prerequisite_milestone_ids', () => {
    const nodes = [
      makeTreeMilestone({ id: 'm3', sequence_order: 3, title: 'M3' }),
      makeTreeMilestone({ id: 'm1', sequence_order: 1, title: 'M1', status: 'COMPLETED' }),
      makeTreeMilestone({ id: 'm2', sequence_order: 2, title: 'M2', status: 'IN_PROGRESS' }),
    ];

    const result = computeRoadmapTreeLayout(nodes, new Set());
    expect(result.isFallbackSequential).toBe(true);
    expect(result.hadInvalidLinks).toBe(false);
    expect(result.milestoneNodes.map(n => n.id)).toEqual(['m1', 'm2', 'm3']);

    const milestoneEdges = result.edges.filter(e => e.kind === 'milestone');
    expect(milestoneEdges.map(e => `${e.from}->${e.to}`)).toEqual(['m1->m2', 'm2->m3']);
    expect(milestoneEdges[0].state).toBe('done');
    expect(milestoneEdges[1].state).toBe('pending');
    expect(milestoneEdges.every(e => e.isFallback === true)).toBe(true);
  });

  it('xếp tầng DAG hình thoi không chồng lấp và sinh đường nối vuông góc bo góc Q', () => {
    const m1 = makeTreeMilestone(
      { id: 'm1', sequence_order: 1, title: 'Nền tảng', status: 'COMPLETED' },
      [makeTaskNode('t1', 'm1', { status: 'COMPLETED' }), makeTaskNode('t2', 'm1')],
    );
    const m2 = makeTreeMilestone(
      {
        id: 'm2',
        sequence_order: 2,
        title: 'Nhánh A',
        status: 'IN_PROGRESS',
        prerequisite_milestone_ids: ['m1'],
      },
      [makeTaskNode('t3', 'm2', { status: 'IN_PROGRESS' }), makeTaskNode('t4', 'm2'), makeTaskNode('t5', 'm2')],
    );
    const m3 = makeTreeMilestone(
      {
        id: 'm3',
        sequence_order: 3,
        title: 'Nhánh B',
        status: 'APPROVED',
        prerequisite_milestone_ids: ['m1'],
      },
      [makeTaskNode('t6', 'm3')],
    );
    const m4 = makeTreeMilestone(
      {
        id: 'm4',
        sequence_order: 4,
        title: 'Tổng hợp',
        status: 'PENDING',
        prerequisite_milestone_ids: ['m2', 'm3'],
      },
      [],
    );

    const result = computeRoadmapTreeLayout([m1, m2, m3, m4], new Set(['m1', 'm2', 'm3']));

    expect(result.isFallbackSequential).toBe(false);
    expect(result.hadInvalidLinks).toBe(false);

    const depthById = new Map(result.milestoneNodes.map(n => [n.id, n.depth]));
    expect(depthById.get('m1')).toBe(0);
    expect(depthById.get('m2')).toBe(1);
    expect(depthById.get('m3')).toBe(1);
    expect(depthById.get('m4')).toBe(2);

    // Zero overlap across ALL milestone and task cards
    const allRects = [...result.milestoneNodes, ...result.taskNodes];
    for (let i = 0; i < allRects.length; i += 1) {
      for (let j = i + 1; j < allRects.length; j += 1) {
        expect(rectsOverlap(allRects[i], allRects[j])).toBe(false);
      }
    }

    // Check branch edges exist for all 6 expanded tasks
    const taskEdges = result.edges.filter(e => e.kind === 'task-branch');
    expect(taskEdges.length).toBe(6);

    // Check diagonal milestone edges contain rounded Q corners
    const milestoneEdges = result.edges.filter(e => e.kind === 'milestone');
    expect(milestoneEdges.length).toBe(4);
    expect(milestoneEdges.every(e => e.path.includes('Q '))).toBe(true);
  });

  it('lọc bỏ liên kết treo/tự trỏ và chỉ phá cạnh ngược gây chu trình mà giữ nguyên cạnh hợp lệ', () => {
    const m1 = makeTreeMilestone({
      id: 'm1',
      sequence_order: 1,
      title: 'M1',
      prerequisite_milestone_ids: ['m1', 'non-existent-id'], // self-loop + dangling
    });
    const m2 = makeTreeMilestone({
      id: 'm2',
      sequence_order: 2,
      title: 'M2',
      prerequisite_milestone_ids: ['m1', 'm3'], // m3 -> m2 creates cycle with m2 -> m3
    });
    const m3 = makeTreeMilestone({
      id: 'm3',
      sequence_order: 3,
      title: 'M3',
      prerequisite_milestone_ids: ['m2'],
    });
    const m4 = makeTreeMilestone({
      id: 'm4',
      sequence_order: 4,
      title: 'M4',
      prerequisite_milestone_ids: ['m3'],
    });

    const result = computeRoadmapTreeLayout([m1, m2, m3, m4], new Set());
    expect(result.hadInvalidLinks).toBe(true);
    expect(result.isFallbackSequential).toBe(false);

    const milestoneEdges = result.edges
      .filter(e => e.kind === 'milestone')
      .map(e => `${e.from}->${e.to}`);

    // Cyclic back-edge m3->m2 broken, acyclic m1->m2, m2->m3, m3->m4 preserved
    expect(milestoneEdges).toEqual(['m1->m2', 'm2->m3', 'm3->m4']);
  });

  it('định tuyến các cạnh nhảy tầng (skip-level) theo rãnh biên riêng biệt không trùng nhau', () => {
    const m1 = makeTreeMilestone({ id: 'm1', sequence_order: 1, title: 'M1' });
    const m2 = makeTreeMilestone({
      id: 'm2',
      sequence_order: 2,
      title: 'M2',
      prerequisite_milestone_ids: ['m1'],
    });
    const m3 = makeTreeMilestone({
      id: 'm3',
      sequence_order: 3,
      title: 'M3',
      prerequisite_milestone_ids: ['m1', 'm2'], // skip-level m1->m3
    });
    const m4 = makeTreeMilestone({
      id: 'm4',
      sequence_order: 4,
      title: 'M4',
      prerequisite_milestone_ids: ['m1', 'm3'], // skip-level m1->m4
    });

    const result = computeRoadmapTreeLayout([m1, m2, m3, m4], new Set());
    const skipEdge1 = result.edges.find(e => e.from === 'm1' && e.to === 'm3');
    const skipEdge2 = result.edges.find(e => e.from === 'm1' && e.to === 'm4');

    expect(skipEdge1).toBeDefined();
    expect(skipEdge2).toBeDefined();
    expect(skipEdge1!.path).toContain('Q ');
    expect(skipEdge2!.path).toContain('Q ');
    expect(skipEdge1!.path).not.toBe(skipEdge2!.path);

    // Extract vertical channel X coordinate (the coordinate after the second Q control point)
    const extractChannelX = (path: string): number => {
      const matches = [...path.matchAll(/Q\s+([\d.-]+)\s+[\d.-]+\s+([\d.-]+)\s+[\d.-]+\s+V/g)];
      return matches.length > 0 ? Number(matches[0][1]) : NaN;
    };

    const ch1 = extractChannelX(skipEdge1!.path);
    const ch2 = extractChannelX(skipEdge2!.path);
    expect(Number.isNaN(ch1)).toBe(false);
    expect(Number.isNaN(ch2)).toBe(false);
    expect(ch1).not.toBe(ch2);
  });

  it('định tuyến cạnh cột mốc liền kề và nhảy tầng đi qua hành lang trống dưới thẻ task mở rộng của anh em', () => {
    const m1 = makeTreeMilestone({ id: 'm1', sequence_order: 1, title: 'Nền tảng' });
    const m2 = makeTreeMilestone(
      {
        id: 'm2',
        sequence_order: 2,
        title: 'Nhánh mở rộng (4 task)',
        prerequisite_milestone_ids: ['m1'],
      },
      [
        makeTaskNode('t1', 'm2'),
        makeTaskNode('t2', 'm2'),
        makeTaskNode('t3', 'm2'),
        makeTaskNode('t4', 'm2'),
      ],
    );
    const m3 = makeTreeMilestone(
      {
        id: 'm3',
        sequence_order: 3,
        title: 'Nhánh thu gọn',
        prerequisite_milestone_ids: ['m1'],
      },
      [makeTaskNode('t5', 'm3')],
    );
    const m4 = makeTreeMilestone(
      {
        id: 'm4',
        sequence_order: 4,
        title: 'Đích hội tụ',
        prerequisite_milestone_ids: ['m2', 'm3'],
      },
      [],
    );
    const m5 = makeTreeMilestone(
      {
        id: 'm5',
        sequence_order: 5,
        title: 'Đích nhảy tầng',
        prerequisite_milestone_ids: ['m4', 'm3'], // m3 -> m5 is skip-level across depth 1 -> depth 3
      },
      [],
    );

    // Only m2 is expanded with 4 tasks; m3 is collapsed in the same layer (depth 1)
    const result = computeRoadmapTreeLayout([m1, m2, m3, m4, m5], new Set(['m2']));

    const m2Tasks = result.taskNodes.filter(t => t.milestoneId === 'm2');
    expect(m2Tasks.length).toBe(4);
    const m2LowestTaskBottom = Math.max(...m2Tasks.map(t => t.y + t.height));
    const m4Node = result.milestoneNodes.find(n => n.id === 'm4')!;

    // Adjacent edge m3 -> m4 horizontal bend Y must lie strictly in (m2LowestTaskBottom, m4.y)
    const m3ToM4 = result.edges.find(e => e.from === 'm3' && e.to === 'm4')!;
    expect(m3ToM4).toBeDefined();
    const adjacentBendMatch = m3ToM4.path.match(/Q\s+[\d.-]+\s+([\d.-]+)\s+[\d.-]+\s+([\d.-]+)\s+H/);
    expect(adjacentBendMatch).toBeTruthy();
    const adjacentHorizontalY = Number(adjacentBendMatch![1]);
    expect(adjacentHorizontalY).toBeGreaterThan(m2LowestTaskBottom);
    expect(adjacentHorizontalY).toBeLessThan(m4Node.y);

    // Skip-level edge m3 -> m5 horizontal exit Y must also lie strictly below m2LowestTaskBottom
    const m3ToM5 = result.edges.find(e => e.from === 'm3' && e.to === 'm5')!;
    expect(m3ToM5).toBeDefined();
    const skipExitMatch = m3ToM5.path.match(/Q\s+[\d.-]+\s+([\d.-]+)\s+[\d.-]+\s+([\d.-]+)\s+H/);
    expect(skipExitMatch).toBeTruthy();
    const skipExitY = Number(skipExitMatch![1]);
    expect(skipExitY).toBeGreaterThan(m2LowestTaskBottom);
    expect(skipExitY).toBeLessThan(m4Node.y);
  });

  it('thu gọn cột mốc khi không nằm trong expandedIds và dùng đúng kích thước thẻ', () => {
    const m1 = makeTreeMilestone(
      { id: 'm1', sequence_order: 1, title: 'M1' },
      [makeTaskNode('t1', 'm1'), makeTaskNode('t2', 'm1')],
    );

    const collapsed = computeRoadmapTreeLayout([m1], new Set());
    expect(collapsed.milestoneNodes[0].width).toBe(MILESTONE_W);
    expect(collapsed.milestoneNodes[0].height).toBe(MILESTONE_H);
    expect(collapsed.milestoneNodes[0].expanded).toBe(false);
    expect(collapsed.taskNodes).toEqual([]);

    const expanded = computeRoadmapTreeLayout([m1], new Set(['m1']));
    expect(expanded.milestoneNodes[0].expanded).toBe(true);
    expect(expanded.taskNodes.length).toBe(2);
    expect(expanded.taskNodes[0].width).toBe(TASK_W);
    expect(expanded.taskNodes[0].height).toBe(TASK_H);
  });

  it('buildOfficialTreeMilestones và buildDraftTreeMilestones ánh xạ đúng dữ liệu OpenAPI', () => {
    const milestones: MilestoneResponse[] = [
      makeMilestone({ id: 'm1', sequence_order: 1, title: 'Chặng 1', status: 'COMPLETED' }),
      makeMilestone({ id: 'm2', sequence_order: 2, title: 'Chặng 2', status: 'IN_PROGRESS' }),
    ];

    const scheduledTasks: ScheduledTaskResponse[] = [
      {
        task_id: 'st-1',
        roadmap_id: 'rm-1',
        milestone_id: 'm1',
        title: 'Hoàn thành bài 1',
        estimated_minutes: 45,
        scheduled_date: '2026-11-02',
        scheduled_start: '2026-11-02T19:00:00Z',
        scheduled_end: '2026-11-02T19:45:00Z',
        status: 'COMPLETED',
        learning_resources: [],
      },
      {
        task_id: 'st-orphan',
        roadmap_id: 'rm-1',
        milestone_id: 'unknown-ms',
        title: 'Task fallback về chặng đầu',
        estimated_minutes: 30,
        scheduled_date: '2026-11-03',
        status: 'OVERDUE',
        learning_resources: [],
      },
    ];

    const official = buildOfficialTreeMilestones(milestones, scheduledTasks, {
      m1: { status: 'PASSED', score: 92 },
    });

    expect(official[0].tasks.map(t => t.id)).toEqual(['st-1', 'st-orphan']);
    expect(official[0].completedTaskCount).toBe(1);
    expect(official[0].totalTaskCount).toBe(2);
    expect(official[0].proveStatus).toBe('PASSED');
    expect(official[0].proveScore).toBe(92);
    expect(official[0].tasks[1].status).toBe('OVERDUE');
    expect(official[0].tasks[1].statusLabel).toBe('Quá hạn');

    const draftTasks: ProposedTaskItemSchema[] = [
      {
        task_id: 'dt-1',
        milestone_id: null,
        milestone_sequence_order: 2,
        title: 'Gán theo sequence order',
        task_type: 'THEORY',
        estimated_minutes: 60,
        scheduled_date: '2026-11-05',
      },
      {
        task_id: null,
        milestone_id: null,
        milestone_sequence_order: 99,
        title: 'Chưa xếp lịch',
        task_type: 'PROJECT',
        estimated_minutes: 90,
        unscheduled_reason: 'Quá tải quỹ giờ tuần',
      },
    ];

    const draft = buildDraftTreeMilestones(milestones, draftTasks);
    expect(draft[1].tasks[0].id).toBe('dt-1');
    expect(draft[1].tasks[0].draftIndex).toBe(0);
    expect(draft[1].tasks[0].taskTypeLabel).toBe('Lý thuyết');
    expect(draft[1].tasks[0].status).toBe('DRAFT');

    // Unmatched sequence order falls back to first milestone
    expect(draft[0].tasks[0].id).toBe('draft-task-1');
    expect(draft[0].tasks[0].draftIndex).toBe(1);
    expect(draft[0].tasks[0].status).toBe('UNSCHEDULED');
    expect(draft[0].tasks[0].unscheduledReason).toBe('Quá tải quỹ giờ tuần');
  });
});
