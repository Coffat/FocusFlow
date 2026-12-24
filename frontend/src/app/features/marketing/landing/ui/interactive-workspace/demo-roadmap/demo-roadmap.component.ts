import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from '../shared/demo-session';

@Component({
  selector: 'ff-demo-roadmap',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['../shared/demo.scss', './demo-roadmap.component.scss'],
  templateUrl: './demo-roadmap.component.html',
})
export class DemoRoadmapComponent {
  readonly s = inject(DemoSession);
  readonly next = output<void>();
}
