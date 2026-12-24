import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from '../shared/demo-session';

@Component({
  selector: 'ff-demo-create',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['../shared/demo.scss', './demo-create.component.scss'],
  
  templateUrl: './demo-create.component.html',
})
export class DemoCreateComponent {
  readonly s = inject(DemoSession);
  readonly ready = this.s.approved;
  readonly next = output<void>();

  choose(value: boolean): void {
    this.s.foundation.set(value);
    this.ready.set(false);
  }
}
