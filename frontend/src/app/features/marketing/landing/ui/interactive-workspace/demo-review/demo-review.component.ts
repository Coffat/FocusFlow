import { ChangeDetectionStrategy, Component, computed, model, signal } from '@angular/core';

@Component({
  selector: 'ff-demo-review',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['../shared/demo.scss', './demo-review.component.scss'],
  
  templateUrl: './demo-review.component.html',
})
export class DemoReviewComponent {
  readonly month = model(false);
  readonly committed = signal(false);
  readonly series = computed(() => this.month() ? [120, 165, 180, 210] : [60, 0, 90, 0, 60, 0, 0]);
  readonly total = computed(() => this.series().reduce((sum, value) => sum + value, 0));
}
