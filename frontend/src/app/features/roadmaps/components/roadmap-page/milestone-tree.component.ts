import { ChangeDetectionStrategy, Component, computed, input, model } from '@angular/core';
import type { MilestoneResponse } from '../../models/roadmap.model';

const column = 238;
const row = 118;

export function layoutMilestones(milestones: readonly MilestoneResponse[]) {
  const items = [...milestones].sort((a, b) => a.sequence_order - b.sequence_order);
  const ids = new Set(items.map(item => item.id));
  const pending = new Set(ids);
  const layers: MilestoneResponse[][] = [];
  const dependencies = new Map(items.map(item => [item.id, item.prerequisite_milestone_ids ?? []]));
  const hasLinks = items.some(item => item.prerequisite_milestone_ids?.length);
  let invalid = items.some(item => item.prerequisite_milestone_ids?.some(id => !ids.has(id)));
  while (hasLinks && !invalid && pending.size) {
    const layer = items.filter(item => pending.has(item.id) &&
      dependencies.get(item.id)?.every(id => !pending.has(id)));
    if (!layer.length) {
      invalid = true;
      break;
    }
    layers.push(layer);
    for (const item of layer) pending.delete(item.id);
  }

  // Sequence is only a reading order when no reliable dependency graph exists.
  const ordered = !hasLinks || invalid;
  const levels = ordered ? items.map(item => [item]) : layers;
  const width = Math.max(1, ...levels.map(level => level.length)) * column;
  const nodes = levels.flatMap((level, depth) => level.map((item, index) => ({
    item,
    x: (width - column * level.length) / 2 + column * (index + 0.5),
    y: row * (depth + 0.5),
  })));
  const positions = new Map(nodes.map(node => [node.item.id, node]));
  const edges = ordered ? [] : nodes.flatMap(node =>
    (dependencies.get(node.item.id) ?? []).flatMap(id => {
      const parent = positions.get(id);
      if (!parent) return [];
      const start = parent.y + 40;
      const end = node.y - 40;
      const mid = (start + end) / 2;
      const path = node.y - parent.y === row
        ? `M${parent.x} ${start} C${parent.x} ${mid} ${node.x} ${mid} ${node.x} ${end}`
        : `M${parent.x} ${start} v19 H4 V${end - 19} H${node.x} V${end}`;
      return [{ path, from: id, to: node.item.id }];
    })
  );
  return { nodes, edges, columns: width / column, width, height: row * levels.length, invalid, ordered, positions };
}

@Component({
  selector: 'ff-milestone-tree',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './milestone-tree.component.scss',
  template: `
    @if (selected(); as current) {
      <details open class="tree" data-testid="milestone-tree">
        <summary>Sơ đồ lộ trình <span>{{ completed() }}/{{ milestones().length }} cột mốc hoàn thành</span></summary>
        <div class="split">
          <div class="viewport" tabindex="0" role="region" aria-label="Sơ đồ cột mốc, dùng phím mũi tên để cuộn">
            <div class="graph" [style.--columns]="layout().columns" [style.height.px]="layout().height">
              <svg aria-hidden="true" preserveAspectRatio="none" [attr.viewBox]="'0 0 ' + layout().width + ' ' + layout().height">
                @for (edge of layout().edges; track $index) {
                  <path [attr.d]="edge.path" [class.related]="edge.from === current.id || edge.to === current.id" />
                }
              </svg>
              @for (node of layout().nodes; track node.item.id) {
                <button type="button" [style.left.%]="100 * node.x / layout().width" [style.top.px]="node.y"
                  [class.done]="node.item.status === 'COMPLETED'" [attr.aria-pressed]="current.id === node.item.id" [title]="node.item.title"
                  [attr.data-testid]="'milestone-node-' + node.item.id" (click)="selectedId.set(node.item.id)">
                  <span aria-hidden="true" class="material-symbols-outlined">
                    {{ node.item.status === 'COMPLETED' ? 'check_circle' : current.id === node.item.id ? 'layers' : 'flag' }}
                  </span>
                  <span><b>{{ node.item.title }}</b><small>{{ status(node.item) }} · {{ node.item.estimated_effort_minutes }} phút</small></span>
                </button>
              }
            </div>
          </div>
          <aside aria-live="polite">
            <small>Cột mốc {{ current.sequence_order }} {{ current.phase_name ? '· ' + current.phase_name : '' }}</small>
            <h2>{{ current.title }}</h2>
            @if (current.description) { <p>{{ current.description }}</p> }
            @if (layout().ordered) {
              <p>{{ layout().invalid ? 'Liên kết chưa hợp lệ. Đang hiển thị theo thứ tự cột mốc.' : 'Hiển thị theo thứ tự cột mốc. Chưa có liên kết tiên quyết.' }}</p>
            } @else if (current.prerequisite_milestone_ids?.length) {
              <b>Cần học trước</b>
              @for (id of current.prerequisite_milestone_ids; track $index) {
                <p>{{ layout().positions.get(id)?.item?.title }}</p>
              }
            }
            @if (current.learning_outcomes?.length) {
              <b>Kết quả cần đạt</b>
              <ul>@for (outcome of current.learning_outcomes; track $index) { <li>{{ outcome }}</li> }</ul>
            }
            @if (current.completion_criteria) { <b>Tiêu chí hoàn thành</b><p>{{ current.completion_criteria }}</p> }
            <ng-content />
          </aside>
        </div>
      </details>
    }
  `,
})
export class MilestoneTreeComponent {
  readonly milestones = input.required<readonly MilestoneResponse[]>();
  readonly selectedId = model.required<string>();
  readonly layout = computed(() => layoutMilestones(this.milestones()));
  readonly selected = computed(() => this.layout().positions.get(this.selectedId())?.item ?? this.layout().nodes[0]?.item);
  readonly completed = computed(() => this.milestones().filter(item => item.status === 'COMPLETED').length);

  status(item: MilestoneResponse): string {
    switch (item.status) {
      case 'COMPLETED': return 'Đã hoàn thành';
      case 'IN_PROGRESS': return 'Đang học';
      case 'APPROVED': return 'Đã duyệt';
      default: return 'Chờ duyệt';
    }
  }
}
