import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  CircleX,
  Copy,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  X,
} from 'lucide-angular';

export type AlertBannerSeverity = 'info' | 'warn' | 'error' | 'success';

@Component({
  selector: 'ff-alert-banner',
  standalone: true,
  imports: [LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        Info,
        AlertTriangle,
        CircleX,
        CheckCircle2,
        Copy,
        Check,
        RefreshCw,
        X,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './alert-banner.component.html',
})
export class AlertBannerComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly severity = input<AlertBannerSeverity>('info');
  readonly title = input<string>('');
  readonly message = input.required<string>();
  readonly correlationId = input<string | null>(null);
  readonly dismissible = input<boolean>(false);
  readonly actionLabel = input<string>('');
  readonly compact = input<boolean>(false);

  readonly actionClick = output<void>();
  readonly dismiss = output<void>();

  readonly copied = signal<boolean>(false);
  private copyTimerId: ReturnType<typeof setTimeout> | null = null;

  readonly ariaRole = computed<'alert' | 'status'>(() => {
    const level = this.severity();
    return level === 'error' || level === 'warn' ? 'alert' : 'status';
  });

  readonly ariaLive = computed<'assertive' | 'polite'>(() =>
    this.severity() === 'error' ? 'assertive' : 'polite',
  );

  readonly iconName = computed<string>(() => {
    switch (this.severity()) {
      case 'warn':
        return 'alert-triangle';
      case 'error':
        return 'circle-x';
      case 'success':
        return 'check-circle-2';
      case 'info':
      default:
        return 'info';
    }
  });

  readonly accentTokens = computed<{ bg: string; border: string; fg: string }>(() => {
    switch (this.severity()) {
      case 'warn':
        return {
          bg: 'var(--warning-soft)',
          border: 'color-mix(in srgb, var(--warning) 30%, transparent)',
          fg: 'var(--warning)',
        };
      case 'error':
        return {
          bg: 'var(--error-soft)',
          border: 'color-mix(in srgb, var(--error) 30%, transparent)',
          fg: 'var(--error)',
        };
      case 'success':
        return {
          bg: 'var(--primary-soft)',
          border: 'color-mix(in srgb, var(--primary) 30%, transparent)',
          fg: 'var(--primary)',
        };
      case 'info':
      default:
        return {
          bg: 'var(--surface-container-low)',
          border: 'color-mix(in srgb, var(--outline-variant) 75%, transparent)',
          fg: 'var(--primary)',
        };
    }
  });

  readonly containerClasses = computed<string>(() =>
    this.compact() ? 'px-3.5 py-2.5 text-xs' : 'px-4 py-3.5 text-sm',
  );

  readonly messageClasses = computed<string>(() => {
    const size = this.compact() ? 'text-xs' : 'text-[13px]';
    const margin = this.title() ? 'mt-0.5' : '';
    return `${size} ${margin}`.trim();
  });

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.clearCopyTimer();
    });
  }

  copyCorrelationId(cid: string): void {
    const trimmed = cid.trim();
    if (!trimmed) {
      return;
    }

    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(trimmed).catch(() => undefined);
    }

    this.copied.set(true);
    this.clearCopyTimer();
    this.copyTimerId = setTimeout(() => {
      this.copied.set(false);
      this.copyTimerId = null;
    }, 2000);
  }

  private clearCopyTimer(): void {
    if (this.copyTimerId !== null) {
      clearTimeout(this.copyTimerId);
      this.copyTimerId = null;
    }
  }
}
