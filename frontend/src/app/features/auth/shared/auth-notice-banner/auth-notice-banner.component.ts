import { AppIconComponent } from '../../../../shared/ui/app-icon/app-icon.component';
import { Component, ChangeDetectionStrategy, input, computed } from '@angular/core';

@Component({
  selector: 'app-auth-notice-banner',
  standalone: true,
  imports: [AppIconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (message() || title()) {
      <div [class]="containerClasses()" [attr.role]="ariaRole()">
        <ff-icon [name]="iconName()" [size]="18" [class]="iconClasses()" />
        <div class="min-w-0 flex-1 leading-relaxed [text-wrap:pretty]">
          @if (title()) {
            @if (type() === 'session-lock') {
              <span class="font-semibold text-[var(--on-surface)]">{{ title() }}: </span>
            } @else {
              <div class="mb-0.5 font-semibold text-[var(--on-surface)]">{{ title() }}</div>
            }
          }
          @if (message()) {
            <span>{{ message() }}</span>
          }
          <ng-content />
        </div>
      </div>
    }
  `
})
export class AuthNoticeBannerComponent {
  readonly type = input<'error' | 'info' | 'success' | 'session-lock'>('info');
  readonly message = input<string>('');
  readonly title = input<string>('');

  readonly ariaRole = computed(() => (this.type() === 'error' ? 'alert' : 'status'));

  readonly iconName = computed(() => {
    switch (this.type()) {
      case 'error':
        return 'error';
      case 'success':
        return 'check_circle';
      case 'session-lock':
        return 'shield';
      case 'info':
      default:
        return 'info';
    }
  });

  readonly containerClasses = computed(() => {
    switch (this.type()) {
      case 'error':
        return 'mb-5 flex items-start gap-2.5 rounded-2xl border border-[var(--error)]/25 bg-[var(--error-soft)] p-3.5 font-sans text-xs text-[var(--on-surface)]';
      case 'success':
        return 'mb-5 flex items-start gap-2.5 rounded-2xl border border-[var(--primary)]/25 bg-[var(--primary-soft)] p-3.5 font-sans text-xs text-[var(--on-surface)]';
      case 'session-lock':
        return 'flex items-start gap-3 rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-3.5 font-sans text-xs text-[var(--on-surface-variant)]';
      case 'info':
      default:
        return 'mb-5 flex items-start gap-2.5 rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-3.5 font-sans text-xs text-[var(--on-surface)]';
    }
  });

  readonly iconClasses = computed(() => {
    switch (this.type()) {
      case 'error':
        return 'shrink-0 text-[18px] text-[var(--error)]';
      case 'success':
        return 'shrink-0 text-[18px] text-[var(--primary)]';
      case 'session-lock':
        return 'mt-0.5 shrink-0 text-base text-primary text-[var(--primary)]';
      case 'info':
      default:
        return 'shrink-0 text-[18px] text-[var(--primary)]';
    }
  });
}
