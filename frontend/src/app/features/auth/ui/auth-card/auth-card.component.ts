import { Component, ChangeDetectionStrategy, input } from '@angular/core';

@Component({
  selector: 'app-auth-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './auth-card.component.html'
})
export class AuthCardComponent {
  readonly showLogo = input<boolean>(true);
  readonly cardClass = input<string>('');
}
