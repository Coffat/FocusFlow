import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

export type SkeletonVariant = 'card' | 'bento' | 'text' | 'timeline';

@Component({
  selector: 'app-skeleton-loader',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './skeleton-loader.component.scss',
  templateUrl: './skeleton-loader.component.html',
})
export class SkeletonLoaderComponent {
  readonly variant = input<SkeletonVariant>('card');
  readonly height = input<string | undefined>(undefined);
  readonly count = input<number>(3);

  readonly repeatArray = computed(() => Array.from({ length: Math.max(1, this.count()) }));
}
