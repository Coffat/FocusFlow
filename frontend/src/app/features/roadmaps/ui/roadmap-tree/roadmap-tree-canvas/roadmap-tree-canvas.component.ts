import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  effect,
  inject,
  input,
  linkedSignal,
  output,
  signal,
  viewChild,
} from '@angular/core';
import {
  AlertTriangle,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  ChevronsDownUp,
  ChevronsUpDown,
  Clock,
  Code2,
  Compass,
  Database,
  FolderKanban,
  Globe,
  Layers,
  Lock,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Maximize2,
  Minus,
  PlayCircle,
  Plus,
  RefreshCw,
  Target,
  Workflow,
} from 'lucide-angular';
import { RoadmapNodePreviewComponent } from '../roadmap-node-preview/roadmap-node-preview.component';
import {
  LayoutEdge,
  LayoutMilestoneNode,
  LayoutTaskNode,
  computeRoadmapTreeLayout,
} from '../shared/roadmap-tree-layout';
import {
  RoadmapNodePreviewPayload,
  RoadmapTreeMilestoneNode,
  RoadmapTreeMode,
  RoadmapTreeTaskNode,
} from '../shared/roadmap-tree.models';

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 1.5;
const ZOOM_STEP = 0.15;
const HOVER_INTENT_MS = 180;
const DRAFT_AUTO_EXPAND_TASK_THRESHOLD = 12;

const MILESTONE_ICONS = [
  'globe',
  'database',
  'code-2',
  'layers',
  'workflow',
  'book-open',
  'compass',
  'target',
] as const;

export function computeDefaultExpandedMilestoneIds(
  milestones: readonly RoadmapTreeMilestoneNode[],
  mode: RoadmapTreeMode = 'official',
): ReadonlySet<string> {
  const withTasks = milestones.filter(m => m.tasks.length > 0);
  if (withTasks.length === 0) {
    return new Set<string>();
  }

  if (mode === 'official') {
    if (milestones.length >= 2) {
      return new Set<string>();
    }
    return new Set(withTasks.map(m => m.id));
  }

  const totalTasks = withTasks.reduce((sum, m) => sum + m.tasks.length, 0);
  if (totalTasks <= DRAFT_AUTO_EXPAND_TASK_THRESHOLD) {
    return new Set(withTasks.map(m => m.id));
  }

  return new Set([withTasks[0].id]);
}

@Component({
  selector: 'ff-roadmap-tree-canvas',
  standalone: true,
  imports: [LucideAngularModule, RoadmapNodePreviewComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        BookOpen,
        Check,
        ChevronDown,
        ChevronRight,
        ChevronsDownUp,
        ChevronsUpDown,
        Clock,
        Code2,
        Compass,
        Database,
        FolderKanban,
        Globe,
        Layers,
        Lock,
        Maximize2,
        Minus,
        PlayCircle,
        Plus,
        RefreshCw,
        Target,
        Workflow,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[class.host-fill]': 'fillContainer() || fullViewport()',
  },
  templateUrl: './roadmap-tree-canvas.component.html',
  styleUrl: './roadmap-tree-canvas.component.scss',
})
export class RoadmapTreeCanvasComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly viewportRef = viewChild<ElementRef<HTMLElement>>('viewportRef');

  readonly milestones = input.required<readonly RoadmapTreeMilestoneNode[]>();
  readonly mode = input<RoadmapTreeMode>('official');
  readonly selectedNodeId = input<string | null>(null);
  readonly fullViewport = input<boolean>(false);
  readonly fillContainer = input<boolean>(false);

  readonly milestoneClick = output<RoadmapTreeMilestoneNode>();
  readonly taskClick = output<{
    milestone: RoadmapTreeMilestoneNode;
    task: RoadmapTreeTaskNode;
  }>();

  // Pan & Zoom state
  readonly panX = signal<number>(0);
  readonly panY = signal<number>(0);
  readonly zoom = signal<number>(1);
  readonly isPanning = signal<boolean>(false);

  private readonly viewportSize = signal<{ width: number; height: number }>({
    width: 0,
    height: 0,
  });
  private lastAutoFitKey: string | null = null;

  // Pointer drag tracking
  private activePointerId: number | null = null;
  private dragStartClientX = 0;
  private dragStartClientY = 0;
  private dragStartPanX = 0;
  private dragStartPanY = 0;

  // Hover intent & preview state
  readonly hoveredNodeId = signal<string | null>(null);
  readonly previewTarget = signal<RoadmapNodePreviewPayload | null>(null);
  readonly previewX = signal<number>(0);
  readonly previewY = signal<number>(0);
  private hoverTimer: ReturnType<typeof setTimeout> | null = null;

  // Expand / collapse per milestone (preserve manual toggles across task edits within same roadmap)
  readonly expandedIds = linkedSignal<
    {
      readonly ids: readonly string[];
      readonly milestones: readonly RoadmapTreeMilestoneNode[];
      readonly mode: RoadmapTreeMode;
    },
    ReadonlySet<string>
  >({
    source: () => {
      const milestones = this.milestones();
      return {
        ids: milestones.map(m => m.id),
        milestones,
        mode: this.mode(),
      };
    },
    computation: (current, previous) => {
      const defaults = computeDefaultExpandedMilestoneIds(current.milestones, current.mode);
      if (!previous || previous.source.ids.length === 0 || previous.source.mode !== current.mode) {
        return defaults;
      }

      const prevById = new Map(previous.source.milestones.map(m => [m.id, m]));
      const hasOverlap = current.ids.some(id => prevById.has(id));
      if (!hasOverlap) {
        return defaults;
      }

      const next = new Set<string>();
      for (const m of current.milestones) {
        if (m.tasks.length === 0) {
          continue;
        }
        const prevMilestone = prevById.get(m.id);
        if (prevMilestone && prevMilestone.tasks.length > 0) {
          if (previous.value.has(m.id)) {
            next.add(m.id);
          }
        } else if (defaults.has(m.id)) {
          next.add(m.id);
        }
      }
      return next;
    },
  });

  readonly layout = computed(() =>
    computeRoadmapTreeLayout(this.milestones(), this.expandedIds()),
  );

  readonly milestoneMap = computed(
    () => new Map(this.milestones().map(m => [m.id, m])),
  );

  readonly milestonesWithTasksCount = computed(
    () => this.milestones().filter(m => m.tasks.length > 0).length,
  );

  readonly allMilestonesExpanded = computed(() => {
    const withTasks = this.milestones().filter(m => m.tasks.length > 0);
    if (withTasks.length === 0) {
      return false;
    }
    const expanded = this.expandedIds();
    return withTasks.every(m => expanded.has(m.id));
  });

  readonly zoomPercent = computed(() => Math.round(this.zoom() * 100));

  readonly stageTransform = computed(
    () => `translate3d(${this.panX()}px, ${this.panY()}px, 0) scale(${this.zoom()})`,
  );

  readonly dotGridGap = computed(() => Math.max(10, Math.round(18 * this.zoom() * 10) / 10));

  readonly activeFocusId = computed(() => this.hoveredNodeId() ?? this.selectedNodeId());

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.clearHoverTimer();
    });

    afterNextRender(() => {
      const el = this.viewportRef()?.nativeElement;
      if (!el) {
        return;
      }
      this.measureViewport(el);

      if (typeof ResizeObserver !== 'undefined') {
        const observer = new ResizeObserver(() => {
          this.measureViewport(el);
        });
        observer.observe(el);
        this.destroyRef.onDestroy(() => observer.disconnect());
      }
    });

    // Auto-fit once whenever the set of milestone IDs changes and viewport dimensions are ready
    effect(() => {
      const msList = this.milestones();
      const { width, height } = this.viewportSize();
      const key = msList.map(m => m.id).join(',');

      if (!key) {
        this.lastAutoFitKey = null;
        return;
      }

      if (width > 0 && height > 0 && this.lastAutoFitKey !== key) {
        this.lastAutoFitKey = key;
        this.fitToView();
      }
    });
  }

  zoomIn(): void {
    this.zoomAtViewportCenter(this.zoom() + ZOOM_STEP);
  }

  zoomOut(): void {
    this.zoomAtViewportCenter(this.zoom() - ZOOM_STEP);
  }

  resetZoom(): void {
    this.zoomAtViewportCenter(1);
  }

  fitToView(): void {
    const currentLayout = this.layout();
    if (currentLayout.width <= 0 || currentLayout.height <= 0) {
      this.panX.set(0);
      this.panY.set(0);
      this.zoom.set(1);
      return;
    }

    const el = this.viewportRef()?.nativeElement;
    const viewportW = el?.clientWidth || this.viewportSize().width || 960;
    const viewportH = el?.clientHeight || this.viewportSize().height || 560;

    const isFull = this.fullViewport();
    const topInset = isFull ? (viewportW <= 640 ? 204 : 176) : 28;
    const sideInset = isFull ? 28 : 28;
    const bottomInset = isFull ? 72 : 32;

    const availW = Math.max(200, viewportW - sideInset * 2);
    const availH = Math.max(200, viewportH - topInset - bottomInset);

    const fitScale = Math.min(availW / currentLayout.width, availH / currentLayout.height, 1);
    const clampedZoom = this.clampZoom(Math.round(fitScale * 100) / 100);

    const scaledW = currentLayout.width * clampedZoom;
    const scaledH = currentLayout.height * clampedZoom;

    const nextPanX = Math.round(sideInset + (availW - scaledW) / 2);
    const nextPanY =
      scaledH < availH
        ? Math.round(topInset + (availH - scaledH) / 2)
        : Math.round(isFull ? topInset : topInset / 2);

    this.zoom.set(clampedZoom);
    this.panX.set(nextPanX);
    this.panY.set(nextPanY);
  }

  toggleMilestoneExpand(milestoneId: string, event: Event): void {
    event.stopPropagation();
    this.hidePreview();
    this.expandedIds.update(current => {
      const next = new Set(current);
      if (next.has(milestoneId)) {
        next.delete(milestoneId);
      } else {
        next.add(milestoneId);
      }
      return next;
    });
  }

  toggleExpandAll(): void {
    this.hidePreview();
    const withTasks = this.milestones().filter(m => m.tasks.length > 0);
    if (withTasks.length === 0) {
      return;
    }
    if (this.allMilestonesExpanded()) {
      this.expandedIds.set(new Set<string>());
    } else {
      this.expandedIds.set(new Set(withTasks.map(m => m.id)));
    }
  }

  onMilestoneSelect(node: LayoutMilestoneNode): void {
    this.hidePreview();
    this.milestoneClick.emit(node.data);
  }

  onTaskSelect(taskNode: LayoutTaskNode): void {
    this.hidePreview();
    const parent = this.milestoneMap().get(taskNode.milestoneId);
    if (!parent) {
      return;
    }
    this.taskClick.emit({ milestone: parent, task: taskNode.data });
  }

  onCanvasPointerDown(event: PointerEvent): void {
    if (event.button !== 0) {
      return;
    }
    const target = event.target as Element | null;
    if (target?.closest('button, a, input, select, textarea, [data-no-pan]')) {
      return;
    }

    this.hidePreview();
    this.activePointerId = event.pointerId;
    this.dragStartClientX = event.clientX;
    this.dragStartClientY = event.clientY;
    this.dragStartPanX = this.panX();
    this.dragStartPanY = this.panY();
    this.isPanning.set(true);

    const el = this.viewportRef()?.nativeElement;
    if (el && typeof el.setPointerCapture === 'function') {
      try {
        el.setPointerCapture(event.pointerId);
      } catch {
        // Ignore synthetic test events without active pointer capture
      }
    }
  }

  onCanvasPointerMove(event: PointerEvent): void {
    if (!this.isPanning() || this.activePointerId !== event.pointerId) {
      return;
    }
    const dx = event.clientX - this.dragStartClientX;
    const dy = event.clientY - this.dragStartClientY;
    this.panX.set(Math.round(this.dragStartPanX + dx));
    this.panY.set(Math.round(this.dragStartPanY + dy));
  }

  onCanvasPointerUp(event: PointerEvent): void {
    if (this.activePointerId !== event.pointerId) {
      return;
    }
    this.isPanning.set(false);
    this.activePointerId = null;

    const el = this.viewportRef()?.nativeElement;
    if (el && typeof el.releasePointerCapture === 'function') {
      try {
        el.releasePointerCapture(event.pointerId);
      } catch {
        // Ignore if capture was not set
      }
    }
  }

  onCanvasWheel(event: WheelEvent): void {
    this.hidePreview();
    if (event.ctrlKey || event.metaKey) {
      event.preventDefault();
      const el = this.viewportRef()?.nativeElement;
      const rect = el?.getBoundingClientRect();
      const pointerX = rect ? event.clientX - rect.left : 0;
      const pointerY = rect ? event.clientY - rect.top : 0;
      const delta = event.deltaY < 0 ? 0.1 : -0.1;
      this.zoomAroundPoint(this.zoom() + delta, pointerX, pointerY);
      return;
    }

    event.preventDefault();
    this.panX.update(x => Math.round(x - event.deltaX));
    this.panY.update(y => Math.round(y - event.deltaY));
  }

  onCanvasKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      this.hidePreview();
      this.hoveredNodeId.set(null);
    }
  }

  onNodePointerEnter(
    nodeId: string,
    payload: RoadmapNodePreviewPayload,
    event: PointerEvent,
  ): void {
    if (event.pointerType === 'touch' || this.isPanning()) {
      return;
    }
    this.hoveredNodeId.set(nodeId);
    this.previewX.set(event.clientX);
    this.previewY.set(event.clientY);
    this.clearHoverTimer();
    this.hoverTimer = setTimeout(() => {
      this.hoverTimer = null;
      if (!this.isPanning()) {
        this.previewTarget.set(payload);
      }
    }, HOVER_INTENT_MS);
  }

  onNodePointerMove(event: PointerEvent): void {
    if (this.isPanning()) {
      return;
    }
    this.previewX.set(event.clientX);
    this.previewY.set(event.clientY);
  }

  onNodePointerLeave(nodeId: string): void {
    this.clearHoverTimer();
    this.previewTarget.set(null);
    if (this.hoveredNodeId() === nodeId) {
      this.hoveredNodeId.set(null);
    }
  }

  onNodePointerDown(): void {
    this.hidePreview();
  }

  onNodeFocus(
    nodeId: string,
    payload: RoadmapNodePreviewPayload,
    event: FocusEvent,
  ): void {
    const target = event.target as HTMLElement | null;
    if (target && typeof target.matches === 'function') {
      try {
        if (!target.matches(':focus-visible')) {
          return;
        }
      } catch {
        // Ignore engines that do not support :focus-visible in matches()
      }
    }
    this.clearHoverTimer();
    this.hoveredNodeId.set(nodeId);
    const el = event.currentTarget as HTMLElement | null;
    const rect = el?.getBoundingClientRect();
    if (rect) {
      this.previewX.set(Math.round(rect.right));
      this.previewY.set(Math.round(rect.top));
    }
    this.previewTarget.set(payload);
  }

  onNodeBlur(nodeId: string): void {
    this.clearHoverTimer();
    this.previewTarget.set(null);
    if (this.hoveredNodeId() === nodeId) {
      this.hoveredNodeId.set(null);
    }
  }

  protected isEdgeRelated(edge: LayoutEdge): boolean {
    const focusId = this.activeFocusId();
    if (!focusId) {
      return false;
    }
    return edge.from === focusId || edge.to === focusId;
  }

  protected isEdgeDimmed(edge: LayoutEdge): boolean {
    const focusId = this.activeFocusId();
    if (!focusId) {
      return false;
    }
    return edge.from !== focusId && edge.to !== focusId;
  }

  protected milestonePreviewPayload(node: LayoutMilestoneNode): RoadmapNodePreviewPayload {
    return { kind: 'milestone', node: node.data };
  }

  protected taskPreviewPayload(taskNode: LayoutTaskNode): RoadmapNodePreviewPayload | null {
    const milestone = this.milestoneMap().get(taskNode.milestoneId);
    if (!milestone) {
      return null;
    }
    return { kind: 'task', milestone, task: taskNode.data };
  }

  protected milestoneIcon(node: LayoutMilestoneNode, index: number): string {
    const order = Math.max(0, (node.data.milestone.sequence_order || index + 1) - 1);
    return MILESTONE_ICONS[order % MILESTONE_ICONS.length];
  }

  protected milestoneSubtitle(node: RoadmapTreeMilestoneNode): string {
    const status = node.milestone.status;
    if (status === 'COMPLETED') {
      return node.proveStatus === 'PASSED' ? 'Đã hoàn thành · Đạt' : 'Đã hoàn thành';
    }
    if (status === 'IN_PROGRESS') {
      return 'Đang học';
    }
    if (status === 'APPROVED') {
      const prereqs = node.milestone.prerequisite_milestone_ids ?? [];
      const map = this.milestoneMap();
      const hasIncompletePrereq = prereqs.some(pid => {
        const prereqNode = map.get(pid);
        return prereqNode && prereqNode.milestone.status !== 'COMPLETED';
      });
      if (hasIncompletePrereq) {
        return 'Chưa mở khóa';
      }
      return this.mode() === 'draft' ? 'Bản nháp' : 'Sẵn sàng';
    }
    return 'Chưa mở khóa';
  }

  protected taskIcon(task: RoadmapTreeTaskNode): string {
    if (task.status === 'OVERDUE') {
      return 'alert-triangle';
    }
    if (task.status === 'UNSCHEDULED') {
      return 'clock';
    }
    if (task.status === 'IN_PROGRESS') {
      return 'play-circle';
    }
    switch (task.taskType) {
      case 'THEORY':
        return 'book-open';
      case 'PRACTICE':
        return 'code-2';
      case 'REVIEW':
        return 'refresh-cw';
      case 'PROJECT':
        return 'folder-kanban';
      default:
        return 'book-open';
    }
  }

  protected taskSubtitle(task: RoadmapTreeTaskNode): string {
    if (task.status === 'COMPLETED') {
      return `Đã hoàn thành · ${task.estimatedMinutes}p`;
    }
    if (task.status === 'OVERDUE') {
      return `Quá hạn · ${task.estimatedMinutes}p`;
    }
    if (task.status === 'UNSCHEDULED') {
      return 'Chưa xếp lịch';
    }
    if (task.status === 'IN_PROGRESS') {
      return `Đang học · ${task.estimatedMinutes}p`;
    }
    const shortDate = this.formatShortDate(task.scheduledDate);
    if (shortDate) {
      return `${shortDate} · ${task.estimatedMinutes}p`;
    }
    return `${task.statusLabel} · ${task.estimatedMinutes}p`;
  }

  private formatShortDate(isoDate: string | null | undefined): string | null {
    if (!isoDate) {
      return null;
    }
    const match = isoDate.trim().match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (match) {
      return `${match[3]}/${match[2]}`;
    }
    return isoDate.trim();
  }

  private measureViewport(el: HTMLElement): void {
    const rect = el.getBoundingClientRect();
    const width = Math.round(rect.width || el.clientWidth);
    const height = Math.round(rect.height || el.clientHeight);
    if (width > 0 && height > 0) {
      this.viewportSize.set({ width, height });
    }
  }

  private zoomAtViewportCenter(nextZoomRaw: number): void {
    const el = this.viewportRef()?.nativeElement;
    const cx = (el?.clientWidth || this.viewportSize().width || 800) / 2;
    const cy = (el?.clientHeight || this.viewportSize().height || 520) / 2;
    this.zoomAroundPoint(nextZoomRaw, cx, cy);
  }

  private zoomAroundPoint(nextZoomRaw: number, pointX: number, pointY: number): void {
    const prevZoom = this.zoom();
    const nextZoom = this.clampZoom(Math.round(nextZoomRaw * 100) / 100);
    if (nextZoom === prevZoom) {
      return;
    }
    const ratio = nextZoom / prevZoom;
    const nextPanX = Math.round(pointX - (pointX - this.panX()) * ratio);
    const nextPanY = Math.round(pointY - (pointY - this.panY()) * ratio);

    this.zoom.set(nextZoom);
    this.panX.set(nextPanX);
    this.panY.set(nextPanY);
  }

  private clampZoom(value: number): number {
    return Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, value));
  }

  private hidePreview(): void {
    this.clearHoverTimer();
    this.previewTarget.set(null);
  }

  private clearHoverTimer(): void {
    if (this.hoverTimer !== null) {
      clearTimeout(this.hoverTimer);
      this.hoverTimer = null;
    }
  }
}
