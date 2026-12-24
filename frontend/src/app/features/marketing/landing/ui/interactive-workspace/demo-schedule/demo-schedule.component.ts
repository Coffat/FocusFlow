import { ChangeDetectionStrategy, Component, inject, output, signal } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from '../shared/demo-session';

@Component({
  selector: 'ff-demo-schedule',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['../shared/demo.scss', './demo-schedule.component.scss'],
  templateUrl: './demo-schedule.component.html',
})
export class DemoScheduleComponent {
  readonly s = inject(DemoSession);
  readonly next = output<void>();
  readonly days = [2, 3, 4, 5, 6];
  readonly mobileDay = signal(4);
}
