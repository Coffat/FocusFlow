import { ChangeDetectionStrategy, Component, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  ChevronRight,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
} from 'lucide-angular';
import {
  BlueprintEmptyStateComponent,
  StarterTemplate,
} from '@shared/ui/blueprint-empty-state/blueprint-empty-state.component';

@Component({
  selector: 'app-dashboard-empty-state',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [BlueprintEmptyStateComponent, RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({ ChevronRight }),
    },
  ],
  templateUrl: './dashboard-empty-state.component.html',
})
export class DashboardEmptyStateComponent {
  readonly selectTemplate = output<StarterTemplate>();
  readonly createCustomRoadmap = output<void>();

  onSelectTemplate(tpl: StarterTemplate): void {
    this.selectTemplate.emit(tpl);
  }

  onCreateCustom(): void {
    this.createCustomRoadmap.emit();
  }
}
