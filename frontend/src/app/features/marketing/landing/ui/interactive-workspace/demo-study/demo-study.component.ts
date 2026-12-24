import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from '../shared/demo-session';

@Component({
  selector: 'ff-demo-study',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['../shared/demo.scss', './demo-study.component.scss'],
  templateUrl: './demo-study.component.html',
})
export class DemoStudyComponent {
  readonly next = output<void>();
  readonly s = inject(DemoSession);
  readonly ratings = [
    { label: 'Mức tự tin', value: this.s.confidence },
    { label: 'Độ khó', value: this.s.difficulty },
    { label: 'Tập trung', value: this.s.focus },
  ];
}
