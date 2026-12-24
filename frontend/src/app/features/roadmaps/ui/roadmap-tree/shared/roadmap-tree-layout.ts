import type {
  RoadmapTreeMilestoneNode,
  RoadmapTreeTaskNode,
} from './roadmap-tree.models';

export const MILESTONE_W = 268;
export const MILESTONE_H = 76;
export const TASK_W = 232;
export const TASK_H = 62;
export const TASK_TOP_GAP = 36;
export const TASK_ROW_GAP = 14;
export const TASK_COL_GAP = 22;
export const COL_GAP = 72;
export const LAYER_GAP = 56;
export const PADDING_X = 72;
export const PADDING_Y = 64;

const SKIP_GUTTER_BASE_OFFSET = 26;
const SKIP_GUTTER_LANE_STEP = 20;

export type LayoutEdgeKind = 'milestone' | 'task-branch';
export type LayoutEdgeState = 'done' | 'active' | 'pending';

export interface LayoutMilestoneNode {
  readonly id: string;
  readonly data: RoadmapTreeMilestoneNode;
  readonly depth: number;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  readonly centerX: number;
  readonly blockX: number;
  readonly blockWidth: number;
  readonly blockHeight: number;
  readonly expanded: boolean;
}

export interface LayoutTaskNode {
  readonly id: string;
  readonly milestoneId: string;
  readonly data: RoadmapTreeTaskNode;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  readonly centerX: number;
}

export interface LayoutEdge {
  readonly id: string;
  readonly kind: LayoutEdgeKind;
  readonly from: string;
  readonly to: string;
  readonly path: string;
  readonly state: LayoutEdgeState;
  readonly isFallback?: boolean;
}

export interface RoadmapTreeLayoutResult {
  readonly milestoneNodes: readonly LayoutMilestoneNode[];
  readonly taskNodes: readonly LayoutTaskNode[];
  readonly edges: readonly LayoutEdge[];
  readonly width: number;
  readonly height: number;
  readonly hadInvalidLinks: boolean;
  readonly isFallbackSequential: boolean;
}

interface MilestoneBlockMetrics {
  readonly node: RoadmapTreeMilestoneNode;
  readonly expanded: boolean;
  readonly taskCols: number;
  readonly taskRows: number;
  readonly taskGridW: number;
  readonly taskGridH: number;
  readonly blockW: number;
  readonly blockH: number;
}

function roundCoord(value: number): number {
  return Math.round(value * 10) / 10;
}

function computeMilestoneEdgeState(
  sourceStatus: string | null | undefined,
  targetStatus: string | null | undefined,
): LayoutEdgeState {
  if (
    sourceStatus === 'COMPLETED' &&
    (targetStatus === 'COMPLETED' || targetStatus === 'IN_PROGRESS')
  ) {
    return 'done';
  }
  if (sourceStatus === 'COMPLETED' || targetStatus === 'IN_PROGRESS') {
    return 'active';
  }
  return 'pending';
}

function computeTaskEdgeState(task: RoadmapTreeTaskNode): LayoutEdgeState {
  if (task.status === 'COMPLETED') {
    return 'done';
  }
  if (task.status === 'IN_PROGRESS') {
    return 'active';
  }
  return 'pending';
}

function buildAdjacentOrthogonalPath(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
  corridorY?: number,
): string {
  const sx = roundCoord(x1);
  const sy = roundCoord(y1);
  const tx = roundCoord(x2);
  const ty = roundCoord(y2);
  const dx = tx - sx;
  const dy = ty - sy;

  if (Math.abs(dx) < 0.5 || dy <= 0) {
    return `M ${sx} ${sy} V ${ty}`;
  }

  const maxR = Math.min(16, Math.abs(dx) / 2, dy / 2);
  const targetBendY =
    corridorY !== undefined
      ? Math.max(sy + maxR, Math.min(ty - maxR, corridorY))
      : sy + dy / 2;
  const midY = roundCoord(targetBendY);
  const dir = dx > 0 ? 1 : -1;
  const r = roundCoord(Math.min(maxR, midY - sy, ty - midY));

  return [
    `M ${sx} ${sy}`,
    `V ${roundCoord(midY - r)}`,
    `Q ${sx} ${midY} ${roundCoord(sx + dir * r)} ${midY}`,
    `H ${roundCoord(tx - dir * r)}`,
    `Q ${tx} ${midY} ${tx} ${roundCoord(midY + r)}`,
    `V ${ty}`,
  ].join(' ');
}

function buildSkipLevelGutterPath(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
  gutterX: number,
  minExitY?: number,
): string {
  const sx = roundCoord(x1);
  const sy = roundCoord(y1);
  const tx = roundCoord(x2);
  const ty = roundCoord(y2);
  const gx = roundCoord(gutterX);

  const exitY = roundCoord(Math.max(sy + 18, minExitY ?? sy + 18));
  const entryY = roundCoord(ty - 18);
  const rOut = roundCoord(Math.min(12, Math.abs(gx - sx) / 2, Math.max(0, exitY - sy)));
  const rIn = roundCoord(Math.min(12, Math.abs(tx - gx) / 2, 16));
  const dirOut = gx > sx ? 1 : -1;
  const dirIn = tx > gx ? 1 : -1;

  return [
    `M ${sx} ${sy}`,
    `V ${roundCoord(exitY - rOut)}`,
    `Q ${sx} ${exitY} ${roundCoord(sx + dirOut * rOut)} ${exitY}`,
    `H ${roundCoord(gx - dirOut * rOut)}`,
    `Q ${gx} ${exitY} ${gx} ${roundCoord(exitY + rOut)}`,
    `V ${roundCoord(entryY - rIn)}`,
    `Q ${gx} ${entryY} ${roundCoord(gx + dirIn * rIn)} ${entryY}`,
    `H ${roundCoord(tx - dirIn * rIn)}`,
    `Q ${tx} ${entryY} ${tx} ${roundCoord(entryY + rIn)}`,
    `V ${ty}`,
  ].join(' ');
}

function buildTaskBranchEdges(
  mNode: LayoutMilestoneNode,
  tasks: readonly LayoutTaskNode[],
  taskCols: number,
): LayoutEdge[] {
  if (tasks.length === 0) {
    return [];
  }

  const startX = roundCoord(mNode.centerX);
  const startY = roundCoord(mNode.y + mNode.height);
  const edges: LayoutEdge[] = [];

  if (taskCols === 1) {
    if (tasks.length === 1) {
      const only = tasks[0];
      edges.push({
        id: `task-edge-${mNode.id}-${only.id}`,
        kind: 'task-branch',
        from: mNode.id,
        to: only.id,
        path: `M ${startX} ${startY} V ${roundCoord(only.y)}`,
        state: computeTaskEdgeState(only.data),
      });
      return edges;
    }

    const firstTask = tasks[0];
    const spineX = roundCoord(firstTask.x - 16);
    const busY = roundCoord(startY + Math.floor(TASK_TOP_GAP / 2));
    const r = roundCoord(Math.min(12, Math.abs(startX - spineX) / 2, busY - startY));

    for (const task of tasks) {
      const targetX = roundCoord(task.x);
      const targetY = roundCoord(task.y + task.height / 2);
      const path = [
        `M ${startX} ${startY}`,
        `V ${roundCoord(busY - r)}`,
        `Q ${startX} ${busY} ${roundCoord(startX - r)} ${busY}`,
        `H ${roundCoord(spineX + r)}`,
        `Q ${spineX} ${busY} ${spineX} ${roundCoord(busY + r)}`,
        `V ${roundCoord(targetY - r)}`,
        `Q ${spineX} ${targetY} ${roundCoord(spineX + r)} ${targetY}`,
        `H ${targetX}`,
      ].join(' ');
      edges.push({
        id: `task-edge-${mNode.id}-${task.id}`,
        kind: 'task-branch',
        from: mNode.id,
        to: task.id,
        path,
        state: computeTaskEdgeState(task.data),
      });
    }
    return edges;
  }

  // 2-column grid layout:
  // Row 0 connects via a crisp top horizontal bus from bottom-center into each card's top-center.
  // Row 1+ branches from the open center vertical spine between col 0 and col 1.
  const busY = roundCoord(startY + Math.floor(TASK_TOP_GAP / 2));

  tasks.forEach((task, index) => {
    const row = Math.floor(index / 2);
    const col = index % 2;
    const isCenteredSingleLast =
      index === tasks.length - 1 && col === 0 && tasks.length % 2 === 1;

    let path: string;
    if (row === 0) {
      const tx = roundCoord(task.centerX);
      const ty = roundCoord(task.y);
      const dx = tx - startX;
      if (Math.abs(dx) < 0.5) {
        path = `M ${startX} ${startY} V ${ty}`;
      } else {
        const dir = dx > 0 ? 1 : -1;
        const r = roundCoord(Math.min(12, Math.abs(dx) / 2, (ty - startY) / 2));
        path = [
          `M ${startX} ${startY}`,
          `V ${roundCoord(busY - r)}`,
          `Q ${startX} ${busY} ${roundCoord(startX + dir * r)} ${busY}`,
          `H ${roundCoord(tx - dir * r)}`,
          `Q ${tx} ${busY} ${tx} ${roundCoord(busY + r)}`,
          `V ${ty}`,
        ].join(' ');
      }
    } else if (isCenteredSingleLast) {
      path = `M ${startX} ${startY} V ${roundCoord(task.y)}`;
    } else {
      const targetY = roundCoord(task.y + task.height / 2);
      const targetX = col === 0 ? roundCoord(task.x + task.width) : roundCoord(task.x);
      const dir = targetX > startX ? 1 : -1;
      const r = roundCoord(Math.min(10, Math.abs(targetX - startX)));
      path = [
        `M ${startX} ${startY}`,
        `V ${roundCoord(targetY - r)}`,
        `Q ${startX} ${targetY} ${roundCoord(startX + dir * r)} ${targetY}`,
        `H ${targetX}`,
      ].join(' ');
    }

    edges.push({
      id: `task-edge-${mNode.id}-${task.id}`,
      kind: 'task-branch',
      from: mNode.id,
      to: task.id,
      path,
      state: computeTaskEdgeState(task.data),
    });
  });

  return edges;
}

export function computeRoadmapTreeLayout(
  milestones: readonly RoadmapTreeMilestoneNode[],
  expandedIds: ReadonlySet<string>,
): RoadmapTreeLayoutResult {
  if (milestones.length === 0) {
    return {
      milestoneNodes: [],
      taskNodes: [],
      edges: [],
      width: 0,
      height: 0,
      hadInvalidLinks: false,
      isFallbackSequential: false,
    };
  }

  // Step 1: Sort milestones by sequence_order & sanitize prerequisite links
  const sorted = [...milestones].sort(
    (a, b) => a.milestone.sequence_order - b.milestone.sequence_order || a.id.localeCompare(b.id),
  );
  const validIds = new Set(sorted.map(m => m.id));
  const activePrereqs = new Map<string, string[]>();
  let hadInvalidLinks = false;

  for (const m of sorted) {
    const rawPrereqs = m.milestone.prerequisite_milestone_ids ?? [];
    const seen = new Set<string>();
    const cleaned: string[] = [];

    for (const prereqId of rawPrereqs) {
      if (!validIds.has(prereqId) || prereqId === m.id) {
        hadInvalidLinks = true;
        continue;
      }
      if (!seen.has(prereqId)) {
        seen.add(prereqId);
        cleaned.push(prereqId);
      }
    }
    activePrereqs.set(m.id, cleaned);
  }

  // Step 2: Kahn topological layering with surgical cycle breaking
  const remaining = new Set(sorted.map(m => m.id));
  const layers: RoadmapTreeMilestoneNode[][] = [];

  while (remaining.size > 0) {
    const readyLayer = sorted.filter(m => {
      if (!remaining.has(m.id)) {
        return false;
      }
      const prereqs = activePrereqs.get(m.id) ?? [];
      return prereqs.every(pid => !remaining.has(pid));
    });

    if (readyLayer.length > 0) {
      layers.push(readyLayer);
      for (const m of readyLayer) {
        remaining.delete(m.id);
      }
      continue;
    }

    // Cycle detected on a subset of remaining milestones: break only cyclic back-edges
    // pointing into the earliest milestone in sequence_order so all acyclic links stay intact.
    hadInvalidLinks = true;
    const earliest = sorted.find(m => remaining.has(m.id));
    if (!earliest) {
      break;
    }
    const existingPrereqs = activePrereqs.get(earliest.id) ?? [];
    activePrereqs.set(
      earliest.id,
      existingPrereqs.filter(pid => !remaining.has(pid)),
    );
  }

  // Step 3: Synthesize sequential chain edges if zero valid milestone edges remain
  let totalValidEdges = 0;
  for (const prereqs of activePrereqs.values()) {
    totalValidEdges += prereqs.length;
  }

  let isFallbackSequential = false;
  let finalLayers = layers;
  const milestoneLinks: Array<{ from: string; to: string; isFallback: boolean }> = [];

  if (totalValidEdges === 0 && sorted.length >= 2) {
    isFallbackSequential = true;
    finalLayers = sorted.map(m => [m]);
    for (let i = 1; i < sorted.length; i += 1) {
      milestoneLinks.push({
        from: sorted[i - 1].id,
        to: sorted[i].id,
        isFallback: true,
      });
    }
  } else {
    for (const m of sorted) {
      const prereqs = activePrereqs.get(m.id) ?? [];
      for (const prereqId of prereqs) {
        milestoneLinks.push({
          from: prereqId,
          to: m.id,
          isFallback: false,
        });
      }
    }
  }

  // Step 4: Compute 2-tier block metrics per layer
  const depthById = new Map<string, number>();
  finalLayers.forEach((layer, depth) => {
    for (const m of layer) {
      depthById.set(m.id, depth);
    }
  });

  const layerMetrics: MilestoneBlockMetrics[][] = finalLayers.map(layer =>
    layer.map(node => {
      const expanded = expandedIds.has(node.id) && node.tasks.length > 0;
      if (!expanded) {
        return {
          node,
          expanded: false,
          taskCols: 0,
          taskRows: 0,
          taskGridW: 0,
          taskGridH: 0,
          blockW: MILESTONE_W,
          blockH: MILESTONE_H,
        };
      }

      const taskCols = node.tasks.length === 1 ? 1 : layer.length <= 2 ? 2 : 1;
      const taskRows = Math.ceil(node.tasks.length / taskCols);
      const taskGridW = taskCols * TASK_W + (taskCols - 1) * TASK_COL_GAP;
      const taskGridH = taskRows * TASK_H + (taskRows - 1) * TASK_ROW_GAP;
      const blockW = Math.max(MILESTONE_W, taskGridW);
      const blockH = MILESTONE_H + TASK_TOP_GAP + taskGridH;

      return {
        node,
        expanded: true,
        taskCols,
        taskRows,
        taskGridW,
        taskGridH,
        blockW,
        blockH,
      };
    }),
  );

  // Count skip-level edges so we reserve clean non-overlapping left/right gutter lanes
  const skipLinks = milestoneLinks.filter(link => {
    const srcDepth = depthById.get(link.from) ?? 0;
    const tgtDepth = depthById.get(link.to) ?? 0;
    return tgtDepth - srcDepth > 1;
  });
  const maxSideSkipLanes = skipLinks.length;
  const gutterReserve =
    maxSideSkipLanes > 0
      ? SKIP_GUTTER_BASE_OFFSET + maxSideSkipLanes * SKIP_GUTTER_LANE_STEP
      : 0;

  const layerWidths = layerMetrics.map(
    metrics =>
      metrics.reduce((sum, item) => sum + item.blockW, 0) +
      Math.max(0, metrics.length - 1) * COL_GAP,
  );
  const layerHeights = layerMetrics.map(metrics =>
    Math.max(MILESTONE_H, ...metrics.map(item => item.blockH)),
  );

  const maxLayerW = Math.max(MILESTONE_W, ...layerWidths);
  const contentLeft = PADDING_X + gutterReserve;
  const contentRight = contentLeft + maxLayerW;
  const canvasWidth = roundCoord(maxLayerW + 2 * (PADDING_X + gutterReserve));

  const milestoneNodes: LayoutMilestoneNode[] = [];
  const taskNodes: LayoutTaskNode[] = [];
  const edges: LayoutEdge[] = [];
  const milestoneById = new Map<string, LayoutMilestoneNode>();

  const layerTopY: number[] = [];
  const layerBottomY: number[] = [];
  let currentY = PADDING_Y;

  layerMetrics.forEach((metrics, depth) => {
    layerTopY[depth] = roundCoord(currentY);
    layerBottomY[depth] = roundCoord(currentY + layerHeights[depth]);
    const layerW = layerWidths[depth];
    let cursorX = contentLeft + (maxLayerW - layerW) / 2;

    for (const item of metrics) {
      const blockX = roundCoord(cursorX);
      const mx = roundCoord(blockX + (item.blockW - MILESTONE_W) / 2);
      const my = roundCoord(currentY);
      const centerX = roundCoord(mx + MILESTONE_W / 2);

      const layoutMilestone: LayoutMilestoneNode = {
        id: item.node.id,
        data: item.node,
        depth,
        x: mx,
        y: my,
        width: MILESTONE_W,
        height: MILESTONE_H,
        centerX,
        blockX,
        blockWidth: item.blockW,
        blockHeight: item.blockH,
        expanded: item.expanded,
      };
      milestoneNodes.push(layoutMilestone);
      milestoneById.set(layoutMilestone.id, layoutMilestone);

      if (item.expanded) {
        const gridStartX = blockX + (item.blockW - item.taskGridW) / 2;
        const gridStartY = my + MILESTONE_H + TASK_TOP_GAP;
        const milestoneTaskNodes: LayoutTaskNode[] = [];
        const totalTasks = item.node.tasks.length;

        item.node.tasks.forEach((task, taskIdx) => {
          const row = Math.floor(taskIdx / item.taskCols);
          const col = taskIdx % item.taskCols;
          const isSingleCenteredLastRow =
            item.taskCols === 2 &&
            taskIdx === totalTasks - 1 &&
            col === 0 &&
            totalTasks % 2 === 1;

          const tx = isSingleCenteredLastRow
            ? roundCoord(centerX - TASK_W / 2)
            : roundCoord(gridStartX + col * (TASK_W + TASK_COL_GAP));
          const ty = roundCoord(gridStartY + row * (TASK_H + TASK_ROW_GAP));

          const layoutTask: LayoutTaskNode = {
            id: task.id,
            milestoneId: item.node.id,
            data: task,
            x: tx,
            y: ty,
            width: TASK_W,
            height: TASK_H,
            centerX: roundCoord(tx + TASK_W / 2),
          };
          taskNodes.push(layoutTask);
          milestoneTaskNodes.push(layoutTask);
        });

        edges.push(...buildTaskBranchEdges(layoutMilestone, milestoneTaskNodes, item.taskCols));
      }

      cursorX += item.blockW + COL_GAP;
    }

    currentY += layerHeights[depth] + (depth < layerMetrics.length - 1 ? LAYER_GAP : 0);
  });

  const canvasHeight = roundCoord(currentY + PADDING_Y);

  // Step 5: Orthogonal rounded-corner Milestone -> Milestone edges
  let leftSkipLane = 0;
  let rightSkipLane = 0;
  const centerMidX = contentLeft + maxLayerW / 2;

  for (const link of milestoneLinks) {
    const src = milestoneById.get(link.from);
    const tgt = milestoneById.get(link.to);
    if (!src || !tgt) {
      continue;
    }

    const startX = src.centerX;
    const startY = src.y + src.blockHeight;
    const endX = tgt.centerX;
    const endY = tgt.y;
    const depthSpan = tgt.depth - src.depth;

    let path: string;
    if (depthSpan <= 1) {
      const corridorY = endY - LAYER_GAP / 2;
      path = buildAdjacentOrthogonalPath(startX, startY, endX, endY, corridorY);
    } else {
      const avgX = (startX + endX) / 2;
      const preferLeft =
        Math.abs(avgX - centerMidX) < 1
          ? leftSkipLane <= rightSkipLane
          : avgX < centerMidX;

      let gutterX: number;
      if (preferLeft) {
        gutterX = contentLeft - SKIP_GUTTER_BASE_OFFSET - leftSkipLane * SKIP_GUTTER_LANE_STEP;
        leftSkipLane += 1;
      } else {
        gutterX = contentRight + SKIP_GUTTER_BASE_OFFSET + rightSkipLane * SKIP_GUTTER_LANE_STEP;
        rightSkipLane += 1;
      }
      const skipExitY = (layerBottomY[src.depth] ?? startY) + 18;
      path = buildSkipLevelGutterPath(startX, startY, endX, endY, gutterX, skipExitY);
    }

    edges.push({
      id: `ms-edge-${src.id}-${tgt.id}`,
      kind: 'milestone',
      from: src.id,
      to: tgt.id,
      path,
      state: computeMilestoneEdgeState(src.data.milestone.status, tgt.data.milestone.status),
      isFallback: link.isFallback,
    });
  }

  return {
    milestoneNodes,
    taskNodes,
    edges,
    width: canvasWidth,
    height: canvasHeight,
    hadInvalidLinks,
    isFallbackSequential,
  };
}
