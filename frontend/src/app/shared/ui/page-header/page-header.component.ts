import { ChangeDetectionStrategy, Component, input } from '@angular/core';

@Component({
  selector: 'ff-page-header',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './page-header.component.html',
  host: { class: 'block' },
})
export class PageHeaderComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string | null>(null);
  readonly headingId = input<string | null>(null);
}
