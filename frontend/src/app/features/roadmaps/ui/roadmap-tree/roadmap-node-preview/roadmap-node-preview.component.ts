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
import { formatEffortMinutes } from '../../../models/roadmap.model';
import {
  RoadmapNodePreviewPayload,
  formatTreeTimeRange,
} from '../shared/roadmap-tree.models';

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
  templateUrl: './roadmap-node-preview.component.html',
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
