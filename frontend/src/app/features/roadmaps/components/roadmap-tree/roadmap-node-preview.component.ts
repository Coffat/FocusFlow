import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import {
  AlertTriangle,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  Circle,
  Clock,
  Flag,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  PlayCircle,
  Sparkles,
} from 'lucide-angular';
import { formatEffortMinutes } from '../../models/roadmap.model';
import {
  RoadmapNodePreviewPayload,
  formatTreeTimeRange,
} from './roadmap-tree.models';

const PREVIEW_WIDTH = 316;
const PREVIEW_ESTIMATED_HEIGHT = 310;
const VIEWPORT_MARGIN = 14;
const CURSOR_OFFSET = 18;

@Component({
  selector: 'ff-roadmap-node-preview',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Award,
        BookOpen,
        Calendar,
        CheckCircle2,
        Circle,
        Clock,
        Flag,
        PlayCircle,
        Sparkles,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './roadmap-node-preview.component.scss',
  template: `
    @if (target(); as payload) {
      <aside
        class="preview-card"
        role="tooltip"
        data-testid="roadmap-node-preview"
        [style.left.px]="position().left"
        [style.top.px]="position().top"
      >
        @if (payload.kind === 'milestone') {
          @let node = payload.node;
          <div class="preview-header">
            <span class="preview-eyebrow">
              Cột mốc #{{ node.milestone.sequence_order }}
              @if (node.milestone.phase_name) {
                · {{ node.milestone.phase_name }}
              }
            </span>
            <span class="status-pill" [attr.data-status]="node.milestone.status">
              <lucide-icon [name]="milestoneStatusIcon(node.milestone.status)" [size]="14" aria-hidden="true" />
              <span>{{ node.statusLabel }}</span>
            </span>
          </div>

          <h4 class="preview-title">{{ node.milestone.title }}</h4>

          @if (node.milestone.description) {
            <p class="preview-desc">{{ node.milestone.description }}</p>
          }

          <div class="preview-metrics">
            <span class="metric-chip">
              <lucide-icon name="clock" [size]="14" aria-hidden="true" />
              <span>{{ formatEffort(node.milestone.estimated_effort_minutes) }}</span>
            </span>
            @if (node.totalTaskCount > 0) {
              <span class="metric-chip">
                <lucide-icon name="flag" [size]="14" aria-hidden="true" />
                <span class="ff-tabular">{{ node.completedTaskCount }}/{{ node.totalTaskCount }} phiên học</span>
              </span>
            }
            @if (node.proveStatus) {
              <span
                class="metric-chip"
                [class.metric-chip--passed]="node.proveStatus === 'PASSED'"
                [class.metric-chip--review]="node.proveStatus === 'NEEDS_REVIEW'"
              >
                <lucide-icon name="award" [size]="14" aria-hidden="true" />
                <span>
                  {{ node.proveStatus === 'PASSED' ? 'Đạt kiểm tra' : 'Cần ôn thêm' }}
                  @if (node.proveScore !== null && node.proveScore !== undefined) {
                    · {{ node.proveScore }}%
                  }
                </span>
              </span>
            }
          </div>

          @if (node.totalTaskCount > 0) {
            <div class="progress-track" aria-hidden="true">
              <div
                class="progress-fill"
                [style.width.%]="progressPercent(node.completedTaskCount, node.totalTaskCount)"
              ></div>
            </div>
          }

          @if (node.milestone.learning_outcomes?.length) {
            <ul class="preview-outcomes">
              @for (outcome of node.milestone.learning_outcomes!.slice(0, 2); track $index) {
                <li>{{ outcome }}</li>
              }
            </ul>
          }
        } @else {
          @let task = payload.task;
          <div class="preview-header">
            <span class="preview-eyebrow">
              {{ task.taskTypeLabel || 'Phiên học' }} · Cột mốc #{{ payload.milestone.milestone.sequence_order }}
            </span>
            <span class="status-pill" [attr.data-status]="task.status">
              <lucide-icon [name]="taskStatusIcon(task.status)" [size]="14" aria-hidden="true" />
              <span>{{ task.statusLabel }}</span>
            </span>
          </div>

          <h4 class="preview-title">{{ task.title }}</h4>

          @if (task.description || task.learningObjective) {
            <p class="preview-desc">{{ task.description || task.learningObjective }}</p>
          }

          <div class="preview-metrics">
            <span class="metric-chip">
              <lucide-icon name="clock" [size]="14" aria-hidden="true" />
              <span class="ff-tabular">{{ task.estimatedMinutes }} phút</span>
            </span>
            @if (task.scheduledDate) {
              <span class="metric-chip">
                <lucide-icon name="calendar" [size]="14" aria-hidden="true" />
                <span class="ff-tabular">
                  @if (task.splitSessionsLabel) {
                    {{ task.splitSessionsLabel }}
                  } @else {
                    {{ task.scheduledDate }}
                  }
                  @if (!task.splitSessionsLabel && formatRange(task.scheduledStart, task.scheduledEnd); as range) {
                    · {{ range }}
                  }
                </span>
              </span>
            } @else if (task.unscheduledReason) {
              <span class="metric-chip metric-chip--review">
                <lucide-icon name="alert-triangle" [size]="14" aria-hidden="true" />
                <span>Chưa xếp lịch</span>
              </span>
            }
            @if (task.learningResources.length > 0) {
              <span class="metric-chip">
                <lucide-icon name="book-open" [size]="14" aria-hidden="true" />
                <span>{{ task.learningResources.length }} tài liệu</span>
              </span>
            }
          </div>
        }

        <div class="preview-hint">Nhấp để xem chi tiết</div>
      </aside>
    }
  `,
})
export class RoadmapNodePreviewComponent {
  readonly target = input<RoadmapNodePreviewPayload | null>(null);
  readonly anchorX = input<number>(0);
  readonly anchorY = input<number>(0);

  readonly position = computed(() => {
    const viewportW = typeof window !== 'undefined' ? window.innerWidth : 1280;
    const viewportH = typeof window !== 'undefined' ? window.innerHeight : 800;

    let left = this.anchorX() + CURSOR_OFFSET;
    if (left + PREVIEW_WIDTH + VIEWPORT_MARGIN > viewportW) {
      left = this.anchorX() - PREVIEW_WIDTH - CURSOR_OFFSET;
    }
    left = Math.max(
      VIEWPORT_MARGIN,
      Math.min(left, Math.max(VIEWPORT_MARGIN, viewportW - PREVIEW_WIDTH - VIEWPORT_MARGIN)),
    );

    let top = this.anchorY() + CURSOR_OFFSET;
    if (top + PREVIEW_ESTIMATED_HEIGHT + VIEWPORT_MARGIN > viewportH) {
      top = this.anchorY() - PREVIEW_ESTIMATED_HEIGHT - CURSOR_OFFSET;
    }
    top = Math.max(
      VIEWPORT_MARGIN,
      Math.min(top, Math.max(VIEWPORT_MARGIN, viewportH - PREVIEW_ESTIMATED_HEIGHT - VIEWPORT_MARGIN)),
    );

    return { left: Math.round(left), top: Math.round(top) };
  });

  protected formatEffort(minutes: number | null | undefined): string {
    return formatEffortMinutes(minutes);
  }

  protected formatRange(
    start: string | null | undefined,
    end: string | null | undefined,
  ): string | null {
    return formatTreeTimeRange(start, end);
  }

  protected progressPercent(completed: number, total: number): number {
    if (total <= 0) {
      return 0;
    }
    return Math.min(100, Math.round((completed / total) * 100));
  }

  protected milestoneStatusIcon(status: string): string {
    switch (status) {
      case 'COMPLETED':
        return 'check-circle-2';
      case 'IN_PROGRESS':
        return 'play-circle';
      case 'APPROVED':
        return 'sparkles';
      default:
        return 'circle';
    }
  }

  protected taskStatusIcon(status: string): string {
    switch (status) {
      case 'COMPLETED':
        return 'check-circle-2';
      case 'IN_PROGRESS':
        return 'play-circle';
      case 'OVERDUE':
      case 'UNSCHEDULED':
        return 'alert-triangle';
      case 'DRAFT':
        return 'sparkles';
      default:
        return 'circle';
    }
  }
}
