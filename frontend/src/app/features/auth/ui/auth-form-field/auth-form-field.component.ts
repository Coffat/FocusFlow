import { AppIconComponent } from '@shared/ui/app-icon/app-icon.component';
import { Component, ChangeDetectionStrategy, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-auth-form-field',
  standalone: true,
  imports: [AppIconComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './auth-form-field.component.html'
})
export class AuthFormFieldComponent {
  readonly label = input.required<string>();
  readonly forId = input<string>('');
  readonly hint = input<string>('');
  readonly linkText = input<string>('');
  readonly linkRoute = input<string>('');
  readonly prefixIcon = input<string>('');
  readonly suffixIcon = input<string>('');
  readonly suffixAriaLabel = input<string>('');
  readonly showSuffix = input<boolean>(false);
  readonly errorMessage = input<string>('');

  readonly suffixClick = output<void>();
}
