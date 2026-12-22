import { Component, ChangeDetectionStrategy, input, output } from '@angular/core';
import {
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  Route,
} from 'lucide-angular';
import { DashboardActiveRoadmap } from '../models/dashboard.model';
import { RoadmapCardComponent } from '../../../shared/components/roadmap-card/roadmap-card.component';

@Component({
  selector: 'app-dashboard-active-roadmaps',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [LucideAngularModule, RoadmapCardComponent],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ Plus, Route }),
    },
  ],
  styles: [':host { display: block; width: 100%; }'],
  template: `
    <div class="bg-white border border-neutral-200/80 rounded-2xl p-6 shadow-xs">
      <!-- Section Header -->
      <div class="flex items-center justify-between mb-5">
        <div class="flex items-center gap-2">
          <lucide-icon name="route" [size]="20" class="text-[var(--primary)]" aria-hidden="true"></lucide-icon>
          <h3 class="font-semibold text-base text-neutral-900">
            Lộ trình Đang theo đuổi
          </h3>
        </div>
        <button
          type="button"
          data-testid="dashboard-active-roadmaps-create-btn"
          (click)="onCreateRoadmap()"
          class="inline-flex items-center gap-1 text-xs font-semibold text-[var(--primary)] hover:text-[var(--primary-container)] transition-colors cursor-pointer bg-transparent border-none p-0"
        >
          <lucide-icon name="plus" [size]="16" aria-hidden="true"></lucide-icon>
          <span>Khởi tạo Lộ trình Mới với AI</span>
        </button>
      </div>

      <!-- Roadmap Cards List -->
      <div class="space-y-3.5">
        @for (roadmap of roadmaps(); track roadmap.id) {
          <app-roadmap-card
            [roadmap]="roadmap"
            variant="compact"
          />
        } @empty {
          <div class="p-6 text-center text-xs text-neutral-500 bg-neutral-50/60 rounded-xl border border-dashed border-neutral-200">
            Chưa có lộ trình nào đang hoạt động.
            <button
              type="button"
              (click)="onCreateRoadmap()"
              class="font-semibold text-[var(--primary)] ml-1 hover:underline cursor-pointer bg-transparent border-none p-0"
            >
              Tạo Lộ trình Học tập Đầu tiên với AI
            </button>
          </div>
        }
      </div>
    </div>
  `,
})
export class DashboardActiveRoadmapsComponent {
  readonly roadmaps = input<DashboardActiveRoadmap[]>([]);
  readonly createRoadmap = output<void>();

  onCreateRoadmap(): void {
    this.createRoadmap.emit();
  }
}
