import { Component, ChangeDetectionStrategy, input, output } from '@angular/core';
import {
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  Plus,
  Route,
} from 'lucide-angular';
import { DashboardActiveRoadmap } from '../../models/dashboard.model';
import { RoadmapCardComponent } from '@shared/ui/roadmap-card/roadmap-card.component';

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
  styleUrl: './dashboard-active-roadmaps.component.scss',
  templateUrl: './dashboard-active-roadmaps.component.html',
})
export class DashboardActiveRoadmapsComponent {
  readonly roadmaps = input<DashboardActiveRoadmap[]>([]);
  readonly createRoadmap = output<void>();

  onCreateRoadmap(): void {
    this.createRoadmap.emit();
  }
}
