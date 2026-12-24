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
import { RouterLink } from '@angular/router';
import {
  AlertTriangle,
  Check,
  Copy,
  Info,
  LUCIDE_ICONS,
  LucideAngularModule,
  LucideIconProvider,
  RefreshCw,
  X,
} from 'lucide-angular';

export type ErrorStateTone = 'error' | 'warn' | 'info';

@Component({
  selector: 'ff-error-state',
  standalone: true,
  imports: [RouterLink, LucideAngularModule],
  providers: [
    {
      provide: LUCIDE_ICONS,
      multi: true,
      useValue: new LucideIconProvider({
        AlertTriangle,
        Info,
        RefreshCw,
        Copy,
        Check,
        X,
      }),
    },
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './error-state.component.html',
})
export class ErrorStateComponent {
  private readonly destroyRef = inject(DestroyRef);

  readonly title = input<string>('Không thể tải dữ liệu');
  readonly message = input.required<string>();
  readonly code = input<string | null>(null);
  readonly showTechnicalCode = input<boolean>(false);
  readonly tone = input<ErrorStateTone>('error');
  readonly correlationId = input<string | null>(null);
  readonly retryLabel = input<string>('Thử lại');
  readonly showRetry = input<boolean>(true);
  readonly secondaryActionLabel = input<string>('');
  readonly secondaryRouterLink = input<string | null>(null);
  readonly dismissible = input<boolean>(false);
  readonly compact = input<boolean>(false);

  readonly retry = output<void>();
  readonly secondaryAction = output<void>();
  readonly dismiss = output<void>();

  readonly copied = signal<boolean>(false);
  private copyTimerId: ReturnType<typeof setTimeout> | null = null;

  readonly ariaRole = computed<'alert' | 'status'>(() =>
    this.tone() === 'error' ? 'alert' : 'status',
  );

  readonly ariaLive = computed<'assertive' | 'polite'>(() =>
    this.tone() === 'error' ? 'assertive' : 'polite',
  );

  readonly iconName = computed<string>(() =>
    this.tone() === 'info' ? 'info' : 'alert-triangle',
  );

  readonly accentTokens = computed<{ bg: string; border: string; fg: string }>(() => {
    switch (this.tone()) {
      case 'warn':
        return {
          bg: 'var(--warning-soft)',
          border: 'color-mix(in srgb, var(--warning) 35%, transparent)',
          fg: 'var(--warning)',
        };
      case 'info':
        return {
          bg: 'var(--primary-soft)',
          border: 'color-mix(in srgb, var(--primary) 30%, transparent)',
          fg: 'var(--primary)',
        };
      case 'error':
      default:
        return {
          bg: 'var(--error-soft)',
          border: 'color-mix(in srgb, var(--error) 30%, transparent)',
          fg: 'var(--error)',
        };
    }
  });

  readonly hasActions = computed<boolean>(
    () => this.showRetry() || Boolean(this.secondaryActionLabel()),
  );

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
