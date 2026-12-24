import { AppIconComponent } from '@shared/ui/app-icon/app-icon.component';
import { Component, ChangeDetectionStrategy, input, computed } from '@angular/core';

@Component({
  selector: 'app-auth-header',
  standalone: true,
  imports: [AppIconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './auth-header.component.html'
})
export class AuthHeaderComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string>('');
  readonly icon = input<string | null>(null);
  readonly iconStyle = input<'circle' | 'inline'>('inline');
  readonly showLogo = input<boolean>(true);

  readonly containerClass = computed(() =>
    this.iconStyle() === 'circle'
      ? 'mb-6'
      : 'space-y-2 mb-6 sm:mb-8 text-center'
  );
}
