import { Component, ChangeDetectionStrategy, input, output } from '@angular/core';

@Component({
  selector: 'app-social-auth',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './social-auth.component.html'
})
export class SocialAuthComponent {
  readonly googleButtonText = input<string>('Google');
  readonly dividerText = input<string>('hoặc tiếp tục với email');
  readonly disabled = input<boolean>(false);

  readonly googleClick = output<void>();
}
